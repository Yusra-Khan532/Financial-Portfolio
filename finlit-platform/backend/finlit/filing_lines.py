"""A line for every filing (task #793, FinLit AI plan C5, docs/finlit-ai/PLAN.md "Never behind"): each exchange announcement FinLit stores gets
its kind and a one-line summary, within the hour, by rules alone (the owner's direction of 18 Dec 2026, plan track F: FinLit does not depend on
an outside AI for this). No model is asked; nothing is invented: every word of a line comes from the filing's own category, subject and opening
text (feed_items.category, title, lead), and every figure in a line is printed in that text (checked, else the figure's clause is left out).

Most exchange subjects are the same sentence around a short subject ("Infosys Limited has informed the Exchange about Investor Presentation",
"X has submitted to the Exchange, the financial results for the period ended September 30, 2026"), so the line is the subject cleaned of that
frame, the category's own words when the subject is empty, and a few details taken by pattern where the exchange prints them: the period of
results, the title of a press release, the count of securities allotted, the date of a meeting, a dividend per share, a credit rating. A line is
at most LINE_MAX characters and is never empty: a filing whose subject says nothing gets its category in plain words.

Stored in feed_items (migration 278): line, line_kind, line_rules (RULES, so a change of rules rewrites every line once), line_at. The job
`filing-lines` (finlit/jobs/registry.py) writes the newest first; /api/feed sends `line` and `lineKind`, so the filings timeline and FinLit AI
(its feed tools read /api/feed) read the same line."""

from __future__ import annotations

import re
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

RULES = "lines-1"
LINE_MAX = 160
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
MON = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

# The kinds, in plain words, each found from the category first and the subject second.
KINDS: List[Tuple[str, re.Pattern]] = [(k, re.compile(p, re.I)) for k, p in (
    ("Results clarification", r"clarification\W{0,3}financial results|reply to clarification"),
    ("Delayed results", r"reasons? for (?:the )?delay(?:ed)?/?non-?submission of financial|delay in (?:submission of )?financial results"),
    ("Results", r"^(?:results?|financial results?|integrated filing\W{0,3}financials?)$|financial results? for the (?:quarter|period|half|year)"),
    ("Call transcript", r"transcript"),
    ("Call recording", r"audio recording|video recording|link of recording|recording of (?:the )?(?:earnings|conference|investor)"),
    ("Investor presentation", r"investor presentation|presentation"),
    ("Investor meet", r"analysts?/institutional investor meet|investor meet|analyst meet|con\.? ?call|conference call|earnings call|schedule of (?:analyst|investor)? ?meet"),
    ("Board meeting", r"^board meeting$|board meeting intimation|intimation of board meeting|prior intimation"),
    ("Board outcome", r"outcome of board meeting|board meeting outcome"),
    ("Dividend", r"dividend"),
    ("Record date", r"record date"),
    ("Bonus or split", r"\bbonus\b|sub-?division|split"),
    ("Buyback", r"buy-?back"),
    ("Fund raising", r"qualified institutional placement|\bqip\b|preferential issue|rights issue|fund raising|raising of funds|private placement|non-convertible debentures|\bncds?\b"),
    ("Allotment", r"allotment"),
    ("ESOP", r"esop|esos|esps|employee stock"),
    ("Order win", r"bagging|receiving of orders|orders?/contracts|letter of (?:award|intent)|order (?:win|inflow)"),
    ("Acquisition", r"acquisition|acquire"),
    ("Merger or demerger", r"scheme of arrangement|amalgamation|merger|demerger"),
    ("Credit rating", r"credit rating"),
    ("Auditor change", r"change in auditors?|auditor"),
    ("Management change", r"change in management|appointment|resignation|cessation|change in director|kmp|company secretary|compliance officer|chief (?:executive|financial)"),
    ("Insolvency", r"insolvency|\bcirp\b|\bnclt\b"),
    ("Exchange query", r"spurt in volume|price movement|clarification sought|clarification\b"),
    ("Monitoring report", r"monitoring agency"),
    ("Deviation statement", r"statement of deviation"),
    ("Related party", r"related party"),
    ("Takeover disclosure", r"takeover|\bsast\b|substantial acquisition"),
    ("Pledge", r"pledge|encumbrance"),
    ("Trading window", r"trading window"),
    ("General meeting", r"\bagm\b|\begm\b|annual general meeting|extra-?ordinary general meeting|postal ballot|e-?voting"),
    ("Newspaper publication", r"newspaper"),
    ("Agreement", r"agreement|\bmou\b|memorandum of understanding"),
    ("Capacity addition", r"capacity"),
    ("Product launch", r"product launch|launch"),
    ("Share certificates", r"share certificate"),
    ("Annual report", r"annual report"),
    ("Press release", r"press release"),
    ("Regulatory action", r"action\(?s?\)? taken|orders? passed|penalt|show cause"),
    ("Update", r"updates?|general"),
)]

# The frame around the subject, taken off (case-insensitive), in this order.
FRAME = [re.compile(p, re.I) for p in (
    r"^.{2,150}?\b(?:has|have)\s+(?:informed|submitted to|intimated|filed with|furnished to)\s+the\s+exchanges?\b[,:]?\s*(?:about|regarding|that|of|on|for|the)?\s*",
    r"^.{2,150}?\b(?:has|have)\s+informed\s+(?:about|regarding)\s+",
    r"^(?:please\s+)?(?:find|note)\s+(?:enclosed|attached|herewith)?\s*",
    r"^(?:intimation|disclosure)\s+(?:of|under|regarding|about|for)\s+",
)]
RESULTS_SPAN = re.compile(r"((?:quarter|period|half[- ]year|year|nine months)(?:\s+(?:and|&)\s+(?:quarter|half[- ]year|year|nine months))?)\s+ended", re.I)
RESULTS_PERIOD = re.compile(r"(?:quarter|period|half[- ]year|year|nine months)\s+ended\s+(?:on\s+)?(\d{1,2})(?:st|nd|rd|th)?[\s-]*([A-Za-z]{3,9})[,\s-]*(\d{4})"
                            r"|(?:quarter|period|half[- ]year|year|nine months)\s+ended\s+(?:on\s+)?([A-Za-z]{3,9})\s+(\d{1,2}),?\s*(\d{4})", re.I)
QUOTED = re.compile(r"[\"\u201c]([^\"\u201d]{4,140})[\"\u201d]")
ALLOT = re.compile(r"allotment of\s+([\d,]+)\s+(?:equity\s+)?(?:shares|securities)(?:[^.]{0,60}?\b(esop|esps|esos|preferential|rights|qip|warrants?|conversion))?", re.I)
DIVIDEND = re.compile(r"(?:dividend of|dividend at|dividend)\s+(?:rs\.?|inr|₹)\s*([\d.,]+)\s*(?:/-)?\s*per\s+(?:equity\s+)?share", re.I)
RATING = re.compile(r"\b(CRISIL|ICRA|CARE|India Ratings|Ind-?Ra|Brickwork|Acuite|Infomerics|Fitch|Moody'?s|S&P)\b[^.]{0,80}?\b((?:IND\s?|CRISIL\s?|CARE\s?|ICRA\s?)?(?-i:[A-D]{1,3}\d?)[+-]?(?:\s?\((?:CE|SO)\))?)(?![A-Za-z0-9])(?:[^.]{0,40}?\b(reaffirm\w*|upgrad\w*|downgrad\w*|assign\w*|withdraw\w*))?", re.I)
MEET_DATE = re.compile(r"\b(?:on|dated?)\s+(\d{1,2})(?:st|nd|rd|th)?[\s-]+([A-Za-z]{3,9})[,\s-]+(\d{4})", re.I)
NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
SPACES = re.compile(r"\s+")


def _clean(s: Optional[str]) -> str:
    return SPACES.sub(" ", str(s or "")).strip(" .;,:-")


def _month(word: str) -> Optional[int]:
    return MONTHS.get((word or "")[:3].lower())


def _date_words(d: str, m: str, y: str) -> Optional[str]:
    mo = _month(m)
    try:
        return datetime(int(y), mo, int(d)).strftime("%d %b %Y").lstrip("0") if mo else None
    except ValueError:
        return None


FIRST_BY_SUBJECT = ("Results clarification", "Delayed results", "Results", "Call transcript", "Call recording", "Investor presentation")


def kind_of(category: Optional[str], subject: str) -> str:
    """The subject decides first for the kinds it names exactly (results filed under "Outcome of Board Meeting", a transcript filed under
    "Analysts/Institutional Investor Meet"), then the category, then the subject for the rest."""
    for name, pat in KINDS:
        if name in FIRST_BY_SUBJECT and pat.search(subject or ""):
            return name
    cat = _clean(category).lower()
    for name, pat in KINDS:
        if cat and pat.search(cat) and name != "Update":
            return name
    for name, pat in KINDS:
        if name != "Update" and pat.search(subject or ""):
            return name
    return "Update"


def subject_of(title: Optional[str], category: Optional[str] = None) -> str:
    """The exchange subject without its frame ("Category: X Limited has informed the Exchange about ...")."""
    s = _clean(title)
    cat = _clean(category)
    if cat and s.lower().startswith(cat.lower() + ":"):
        s = _clean(s[len(cat) + 1:])
    for _ in range(2):
        for f in FRAME:
            s2 = f.sub("", s, count=1)
            if s2 and s2 != s and len(s2) >= 3:
                s = _clean(s2)
    return s[:1].upper() + s[1:] if s else s


def _cut(s: str, n: int = LINE_MAX) -> str:
    s = _clean(s)
    if len(s) <= n:
        return s
    cut = s[: n - 1].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return cut + "…"


# A short subject that only names the kind ("Transcript", "Link of Recording") gets the kind in plain words.
PLAIN = {"Call transcript": "Transcript of the earnings call", "Call recording": "Recording of the earnings call",
         "Investor presentation": "Investor presentation", "Investor meet": "Analyst or investor meeting", "Board meeting": "Board meeting notice",
         "Board outcome": "Outcome of the board meeting", "Monitoring report": "Monitoring agency report on the use of issue proceeds",
         "Deviation statement": "Statement of deviation in the use of issue proceeds", "Trading window": "Trading window closure",
         "Newspaper publication": "Newspaper publication", "Annual report": "Annual report"}
GENERIC = ("general update", "update", "general", "other", "press release", "disclosure of material issue", "announcement", "intimation")


def _first_sentence(lead: Optional[str]) -> str:
    """The filing's own first sentence (feed_items.lead: the exchange's description, or the opening of the PDF with the letter's furniture taken
    out by filing_text.py), when it has one worth a line."""
    t = _clean(lead)
    if len(t) < 20:
        return ""
    m = re.match(r"(.{20,240}?[a-z0-9)%])\.(?:\s|$)", t)
    return _clean(m.group(1) if m else t)


def figures_ok(line: str, source: str) -> bool:
    """Every number in the line is printed in the filing's own text (commas ignored)."""
    src = re.sub(r"(?<=\d),(?=\d)", "", source or "")
    return all(re.sub(r",", "", n) in src for n in NUM.findall(line))


def line_of(category: Optional[str], title: Optional[str], lead: Optional[str] = None) -> Tuple[str, str]:
    """(line, kind) for one filing. Pure: tested. Never empty."""
    cat = _clean(category)
    subj = subject_of(title, cat)
    text = f"{cat}. {title or ''}. {lead or ''}"
    kind = kind_of(cat, subj)
    line = ""
    if kind == "Results":
        m = RESULTS_PERIOD.search(text)
        num = re.search(r"ended\s+(?:on\s+)?(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})", text, re.I)
        when = (_date_words(num.group(1), MON[int(num.group(2)) - 1] if 1 <= int(num.group(2)) <= 12 else "", num.group(3)) if num else
                _date_words(m.group(1), m.group(2), m.group(3)) if m and m.group(1) else
                _date_words(m.group(5), m.group(4), m.group(6)) if m else None)
        sp = RESULTS_SPAN.search(text)
        span = SPACES.sub(" ", sp.group(1).lower()).replace("&", "and") if sp else "period"
        audited = "Unaudited financial results" if re.search(r"\bun-?audited\b", subj, re.I) else (
            "Audited financial results" if re.search(r"\baudited\b", subj, re.I) else "Financial results")
        line = f"{audited} for the {span} ended {when}" if when else (subj if len(subj) > 8 else "Financial results")
    elif kind == "Press release":
        q = QUOTED.search(title or "")
        line = f"Press release: \u201c{_clean(q.group(1))}\u201d" if q else subj
    elif kind == "Allotment":
        a = ALLOT.search(text)
        if a:
            why = {"esop": "under ESOP", "esps": "under ESOP", "esos": "under ESOP", "preferential": "on preferential basis", "rights": "in a rights issue",
                   "qip": "in a QIP", "warrant": "on conversion of warrants", "warrants": "on conversion of warrants", "conversion": "on conversion"}.get(
                (a.group(2) or "").lower(), "")
            line = f"Allotment of {a.group(1)} securities" + (f" {why}" if why else "")
    elif kind == "Dividend":
        d = DIVIDEND.search(text)
        if d:
            line = f"Dividend of ₹{d.group(1).rstrip('.')} per share"
    elif kind == "Credit rating":
        r = RATING.search(text)
        if r:
            grade = r.group(2).strip().replace("-", "\u2212")          # a true minus: the plain one at the end of a line is taken for a dash and cut
            line = f"Credit rating: {r.group(1)} {grade}" + (f", {r.group(3).lower()}" if r.group(3) else "")
    elif kind in ("Investor meet", "Board meeting"):
        md = MEET_DATE.search(subj) or MEET_DATE.search(lead or "")
        base = subj if len(subj) > 6 else ("Analyst or investor meeting" if kind == "Investor meet" else "Board meeting")
        when = _date_words(*md.groups()) if md else None
        line = base + (f" on {when}" if when and when not in base else "")
    elif kind == "Exchange query":
        low = text.lower()
        line = ("The exchange asked about a spurt in trading volume" if "spurt in volume" in low else
                "The exchange asked about a price movement" if "price movement" in low else subj)
    if not line:
        generic = len(subj) <= 3 or subj.lower() == cat.lower() or subj.lower().rstrip("s") in GENERIC
        first = _first_sentence(lead) if generic else ""
        line = first or (subj if not generic else (cat or "Exchange filing"))
        if kind in PLAIN and (generic or len(subj) < 24):
            line = PLAIN[kind]
        elif kind != "Update" and kind.lower() not in line.lower() and len(line) < 40:
            line = f"{kind}: {line}"
    line = _cut(line)
    if not figures_ok(line, text):                         # a figure not printed in the filing never stays in its line
        line = _cut(subj or cat or "Exchange filing")
        if not figures_ok(line, text):
            line = cat or "Exchange filing"
    return line, kind


# ------------------------------------------------------------------------------------------------ the job
MARKET_LIMIT = 4000
IST_OFFSET_MIN = 330


def market_hours(now: Optional[datetime] = None) -> bool:
    """Monday to Friday 09:15 to 15:30 IST."""
    from datetime import timedelta, timezone
    t = (now or datetime.now(timezone.utc)).astimezone(timezone(timedelta(minutes=IST_OFFSET_MIN)))
    return t.weekday() < 5 and (9, 15) <= (t.hour, t.minute) < (15, 30)
TODO_NEW = "SELECT id, category, title, lead FROM feed_items WHERE line IS NULL AND source = $1 ORDER BY id DESC LIMIT $2"   # feed_items_line_todo_idx
RECENT_IDS = 300_000            # the newest this many feed ids are looked at again for a newer rules version or a text that arrived since the line
TODO_AGAIN = ("SELECT id, category, title, lead FROM feed_items WHERE id > (SELECT coalesce(max(id), 0) FROM feed_items) - $3 AND source = $1 "
              "AND line IS NOT NULL AND (line_rules IS DISTINCT FROM $2 OR (lead IS NOT NULL AND line_from_lead IS NOT TRUE)) ORDER BY id DESC LIMIT $4")


async def run(store: Any, max_minutes: float = 8.0, batch: int = 2000, limit: int = 200_000) -> Dict[str, Any]:
    """`filing-lines`: the newest filings without a line (or with an older rules version, or whose text arrived since), a batch at a time, until
    the time box or `limit`. Database and regular expressions only; resumable (each batch is written as it is made)."""
    from .feed import FILING_SOURCE
    started = time.monotonic()
    done, kinds = 0, {}
    if market_hours():
        limit = min(limit, MARKET_LIMIT)       # the backlog of old filings moves outside market hours; new filings need only dozens a run
    while done < limit and time.monotonic() - started < max_minutes * 60:
        async with store.pool.acquire() as conn:
            n = min(batch, limit - done)
            rows = await conn.fetch(TODO_NEW, FILING_SOURCE, n) or await conn.fetch(TODO_AGAIN, FILING_SOURCE, RULES, RECENT_IDS, n)
            if not rows:
                break
            out = []
            for r in rows:
                line, kind = line_of(r["category"], r["title"], r["lead"])
                kinds[kind] = kinds.get(kind, 0) + 1
                out.append((r["id"], line, kind, r["lead"] is not None))
            await conn.execute(
                "UPDATE feed_items f SET line = u.line, line_kind = u.kind, line_rules = $5, line_from_lead = u.fl, line_at = now() "
                "FROM unnest($1::bigint[], $2::text[], $3::text[], $4::bool[]) AS u(id, line, kind, fl) WHERE f.id = u.id",
                [o[0] for o in out], [o[1] for o in out], [o[2] for o in out], [o[3] for o in out], RULES)
        done += len(rows)
    async with store.pool.acquire() as conn:
        left = await conn.fetchval("SELECT count(*) FROM (SELECT 1 FROM feed_items WHERE line IS NULL AND source = $1 LIMIT 100001) x", FILING_SOURCE)
        newest = await conn.fetchval("SELECT extract(epoch FROM now() - min(created_at)) / 60 FROM (SELECT created_at FROM feed_items WHERE line IS NULL "
                                     "AND source = $1 ORDER BY id DESC LIMIT 500) x WHERE created_at >= now() - interval '1 day'", FILING_SOURCE)
    return {"status": "ok", "written": done, "kinds": dict(sorted(kinds.items(), key=lambda x: -x[1])[:20]), "left": int(left),
            "leftNote": "100,000 or more" if left > 100000 else None, "oldestWaitingTodayMin": round(float(newest), 1) if newest else None,
            "rules": RULES, "seconds": round(time.monotonic() - started, 1)}


async def has_work(store: Any) -> Optional[bool]:
    """The probe: a stored filing has no line yet, or a recent one has a newer text or older rules. Index reads, milliseconds."""
    from .feed import FILING_SOURCE
    try:
        async with store.pool.acquire() as conn:
            if await conn.fetchval("SELECT EXISTS (SELECT 1 FROM feed_items WHERE line IS NULL AND source = $1)", FILING_SOURCE):
                return True
            return bool(await conn.fetch(TODO_AGAIN, FILING_SOURCE, RULES, 20_000, 1))
    except Exception:
        return None
