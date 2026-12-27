"""FinLit AI: a company's earnings calls and their stored summaries (task #882; FinLit AI plan A8, the coverage check's family "concalls").

FinLit holds two stores about calls, and FinLit AI could read neither (coverage.FAMILIES listed tools=() for them):
  - the Concall Monitor (finlit/concall, docs/CONCALLS.md, job `concalls`): every call filing the company made with NSE, read once from its letter:
    the schedule (the call's date and time), the recording (its audio link), the transcript and the investor presentation, each with its exchange
    link and filed date, grouped into one card per call; and `concall_summaries`, the AI summary of a call written ONCE from its transcript (or its
    presentation) when a member on a paid plan pressed AI Summary, kept and shown to every paid plan after that, each point ending with the page of the
    document it cites, e.g. "(p. 5)" or "(pp. 5, 7)" (the citations were checked against the pages when it was written, task #432);
  - the earnings-call questions (finlit/earnings, docs/EARNINGS-CALLS.md, job `earnings-calls`): the quarters whose transcripts FinLit read for its
    fixed questions, open to everyone as a list (the answers themselves are Gold and counted per month, so this tool lists the quarters and never opens
    an answer: opening one would use one of the member's calls of the month without their asking).

`get_earnings_calls` reads both as the member, through the website's own routes (ask/gateway.py), so a plan sees here exactly what it sees on the
website: GET /api/concalls/company/{symbol} (the cards, and a stored summary's text only for a plan that opens AI summaries; a visitor or the Free
plan gets the reason, never a word of the text) and GET /api/earnings-calls/{symbol}. Nothing is written: no summary is made, nobody's summaries are
used. Every line given is text FinLit stored; the tool only reshapes it (a call's filings in one list, a summary's points with their pages as numbers)
and never adds a word of its own. Every blank says why, in the route's own words (not filed yet within SEBI LODR's window, not filed at all, the
plan, not written yet). Pure helpers (`call_row`, `summary_lines`, `pick_summary`) are tested in tests/test_ask_concalls_882.py."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from ..mcp.gateway import Gateway, ToolError
from ..mcp.schema import SYMBOL_SCHEMA, clean_symbol
from ..mcp.tools import Out, Tool

NAME = "get_earnings_calls"
SOURCE = ("FinLit's Concall Monitor (finlitventures.com/concalls): the call filings the company made with NSE (schedule, recording, transcript, "
          "investor presentation) and the AI summary of a call FinLit stored, written once from the call's transcript or presentation")
DOC_NAMES = {"transcript": "Call transcript", "presentation": "Investor presentation"}
KINDS = (("schedule", "schedule"), ("recording", "listen"), ("transcript", "transcript"), ("presentation", "ppt"))
MAX_LINES = 60                # points of one summary given at most (a stored summary has about 20 to 40)
MAX_QUARTERS = 8

# A point's page reference, the same forms the Concall Monitor's summary writes and checks (concall/api.PAGE_REF, frontend/src/lib/pageRefs.ts):
# "(p. 5)", "(pp. 5, 7)", "(pp. 5-7)", "(p. 5, p. 10)", "(p. 10 and p. 47)".
_PITEM = r"(?:pp?\.\s*)?\d+(?:\s*[-–]\s*\d+)?"
PAGE_REF = re.compile(r"\s*\((pp?\.\s*\d+(?:\s*[-–]\s*\d+)?(?:\s*(?:,|and|&)\s*" + _PITEM + r")*)\)")


def _pages(line: str) -> List[int]:
    """The pages a point cites, in order, each once: "(pp. 5-7)" -> [5, 6, 7]. A range is capped at 30 pages, as the summary's own check caps it."""
    out: List[int] = []
    for grp in PAGE_REF.findall(line):
        for lo, hi, one in re.findall(r"(\d+)\s*[-–]\s*(\d+)|(\d+)", grp):
            out.extend([int(one)] if one else range(int(lo), min(int(hi), int(lo) + 30) + 1))
    return list(dict.fromkeys(out))


def _heading(ln: str) -> Optional[tuple]:
    """(level, words) for a heading line: "## Figures" -> (2, "Figures"), "### Orders" -> (3, "Orders"), "**Outlook**" -> (2, "Outlook")."""
    s = ln.strip()
    if s.startswith("#"):
        level = len(s) - len(s.lstrip("#"))
        return (3 if level >= 3 else 2), s.lstrip("#").strip()
    if s.startswith("**") and s.rstrip(":").endswith("**"):
        return 2, s.rstrip(":").strip("*").strip()
    return None


def summary_lines(text: str, limit: int = MAX_LINES) -> List[Dict[str, Any]]:
    """A stored summary as its points: each with the heading (and subheading) it sits under, its words exactly as stored with only the bullet mark
    and the page reference taken off, and the pages it cites as numbers ([] when the point cites none). Nothing is added or reworded. Pure: tested."""
    out: List[Dict[str, Any]] = []
    head = sub = None
    for raw in (text or "").splitlines():
        if not raw.strip():
            continue
        h = _heading(raw)
        if h:
            head, sub = (h[1], None) if h[0] == 2 else (head, h[1])
            continue
        words = raw.strip().lstrip("-•*").strip()
        if not words:
            continue
        pages = _pages(words)
        line: Dict[str, Any] = {"heading": head}
        if sub:
            line["subheading"] = sub
        line.update({"text": PAGE_REF.sub("", words).strip(), "pages": pages})
        out.append(line)
        if len(out) >= limit:
            break
    return out


def _doc(d: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(d, dict) or not d.get("link"):
        return None
    return {"link": d["link"], "filed": d.get("filed"), "title": d.get("title"), **({"pages": d["pages"]} if d.get("pages") else {})}


def call_row(card: Dict[str, Any]) -> Dict[str, Any]:
    """One call as the tool gives it: when (the date and time the filings state, else why not), what (earnings or investor call, the quarter), and
    each filing in one list: kind schedule / recording / transcript / presentation, its exchange link and filed date, or why it is missing. Pure: tested."""
    filings: List[Dict[str, Any]] = []
    missing: Dict[str, str] = {}
    for kind, key in KINDS:
        part = card.get(key)
        if kind == "schedule":
            d = _doc(part)
            if d:
                filings.append({"kind": kind, **d})
            continue
        part = part or {}
        d = _doc(part.get("doc") or part.get("letter"))
        if d:
            f = {"kind": kind, **d}
            if kind == "recording":
                if part.get("audio"):
                    f["audio"] = part["audio"]
                elif part.get("page"):
                    f["recordingPage"] = part["page"]
                if part.get("pageNote"):
                    f["note"] = part["pageNote"]
            filings.append(f)
        elif kind == "recording" and part.get("audio"):
            filings.append({"kind": kind, "audio": part["audio"]})
        elif part.get("why"):
            missing[kind] = part["why"]
    row: Dict[str, Any] = {"date": card.get("date"), "time": card.get("timeLabel"), "timeIST": card.get("time")}
    if card.get("dateNote"):
        row["dateNote"] = card["dateNote"]
    if card.get("timeNote"):
        row["timeNote"] = card["timeNote"]
    row.update({"kind": card.get("kind"), "quarter": card.get("quarter"), "resultsCall": bool(card.get("resultsCall")),
                "upcoming": bool(card.get("upcoming")), "filings": filings})
    if card.get("resultsDay"):
        row["resultsDay"] = card["resultsDay"]
    if card.get("resultsNote"):
        row["resultsNote"] = card["resultsNote"]
    if missing:
        row["notFiled"] = missing
    return row


def pick_summary(cards: List[Dict[str, Any]], call_date: str = "") -> Optional[int]:
    """Which call's stored summary to give in full: the call on `call_date` when asked, else the newest call whose summary is stored and open. Each
    summary runs to many points, so one is given whole and the others are named (ask again with their date). Pure: tested."""
    has = [i for i, c in enumerate(cards) if isinstance(c.get("summary"), dict) and c["summary"].get("text")]
    if call_date:
        return next((i for i in has if cards[i].get("date") == call_date), None)
    return has[0] if has else None


async def get_earnings_calls(gw: Gateway, a: Dict[str, Any]) -> Out:
    sym = clean_symbol(a["symbol"])
    want = str(a.get("call_date") or "").strip()
    body = await gw.json(f"/api/concalls/company/{sym}", {"limit": a.get("calls", 4)}, subject=f"The earnings calls of {sym}")
    cards = list((body or {}).get("calls") or [])
    pick = pick_summary(cards, want)
    rows: List[Dict[str, Any]] = []
    for i, c in enumerate(cards):
        row = call_row(c)
        s = c.get("summary") if isinstance(c.get("summary"), dict) else {}
        if s.get("text"):
            doc = DOC_NAMES.get(s.get("source") or "", "Call document")
            if i == pick:
                row["summary"] = {"writtenFrom": doc, "link": s.get("link"), "written": (s.get("written") or "")[:10] or None,
                                  "lines": summary_lines(s["text"])}
            else:
                row["summary"] = {"stored": True, "writtenFrom": doc, "how": f"Ask again with call_date {c.get('date')} for this summary's points."
                                  if c.get("date") else "Stored; its points are given for one call at a time."}
        else:
            row["summary"] = {"why": s.get("why") or "No summary is stored for this call."}
        rows.append(row)
    try:     # the quarters whose transcripts FinLit's earnings-call questions read (the list is open to every plan; the answers are never opened here)
        ec = await gw.json(f"/api/earnings-calls/{sym}", subject=f"The earnings-call questions of {sym}")
    except ToolError:
        ec = None
    quarters = [{"quarter": q.get("label"), "callDate": q.get("callDate"), "filed": q.get("filedAt"), "transcript": q.get("transcriptUrl"),
                 "pages": q.get("pages")} for q in ((ec or {}).get("calls") or [])[:MAX_QUARTERS]]
    data: Dict[str, Any] = {"symbol": sym, "name": (body or {}).get("name") or (ec or {}).get("name"), "calls": rows,
                            "callsStored": (body or {}).get("total", len(rows))}
    if quarters:
        data["questionTranscripts"] = quarters
    notes: List[str] = []
    if not rows:
        notes.append((body or {}).get("why") or f"No call filings of {sym} are stored on FinLit's Concall Monitor.")
    else:
        notes.append("Each call's date and time are as the company's own filings state them (IST); a blank says why. filings: each document the "
                     "company filed with NSE for the call, with its exchange link and filed date; notFiled: why a document is not there "
                     "(companies file the recording within 24 hours and the transcript within 5 working days of the call, SEBI LODR).")
        notes.append("resultsCall: true marks the quarter's results call, held on the day of the company's results filing (resultsDay) or up to "
                     "10 days after it. Only that call is \"the <quarter> call\" or \"the results call\"; every other call is an investor call, "
                     "even when it is about the same quarter. When no call has resultsCall true, say that no results call is identified for "
                     "the quarter; where a call carries resultsNote, FinLit holds no results filing for that quarter: say that it can't tell which call is "
                     "the results call.")
    if want and pick is None:
        notes.append(f"No stored summary that this member's plan opens is held for a call on {want}; each call's summary field says why.")
    if pick is not None:
        notes.append("summary.lines: FinLit's stored AI summary of the call, written once from the document named in writtenFrom; each line is the "
                     "summary's own words, with the pages of that document it cites. Quote a line as it is, never add to it, and cite it as "
                     "[<writtenFrom>, <the call's date>, p.<page>] with the document's link; a line with no pages cites none.")
    elif rows and not (body or {}).get("summariesOpen"):
        notes.append("The AI summaries of calls are part of every paid plan, which this member's plan does not include: say so; the filings and "
                     "their links are open to everyone.")
    if quarters:
        notes.append("questionTranscripts: the quarters whose call transcripts FinLit read for its earnings-call questions (the company page). "
                     "Their answers are part of the Gold plan and count against the member's calls of the month, so they are not opened here.")
    return Out(data, as_of=(body or {}).get("readAt"), source=SOURCE, routes=[f"/api/concalls/company/{sym}", f"/api/earnings-calls/{sym}"], notes=notes)


def tool() -> Tool:
    return Tool(NAME, "Earnings calls",
                "A company's recent earnings and investor calls from its own NSE filings, upcoming first, then newest: the call's date and time as the "
                "filings state them, earnings or investor call, the quarter, and each filing (schedule, recording with its audio link, transcript, "
                "investor presentation) with its exchange link and filed date, or why it is not filed. Where FinLit stored the call's AI summary and "
                "this member's plan opens it, the summary's points, each with the pages of the transcript or presentation it cites. Also the "
                "quarters whose transcripts FinLit read for its earnings-call questions.",
                {"symbol": dict(SYMBOL_SCHEMA),
                 "calls": {"type": "integer", "minimum": 1, "maximum": 8, "default": 4, "description": "How many of the company's calls (at most 8)"},
                 "call_date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$",
                               "description": "Optional: the call (YYYY-MM-DD) whose stored summary to give; by default the newest one stored"}},
                get_earnings_calls, ["symbol"])
