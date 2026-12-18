"""Company briefs without an outside model (FinLit AI plan F3; the owner, 18 Dec 2026: FinLit must not depend on outside AI).

The company-brief job asks Gemini to fill the brief's template (core.TEMPLATE) from the company's annual report and filings, then validate() and
check() keep only lines whose quoted strings are on their pages; a person publishes the draft. This fills the same template from the documents' own
sentences: "about" from the sentences that describe the business ("the company is engaged in ...", "we manufacture ..."), "segments" from the
sentences that name a segment, "recent" from each newer filing's first sentence; every line is a sentence the company filed, and each cites its
page with a quoted string taken from that sentence, so check() can find it. Key figures, the group's companies and the revenue mix need tables
read with care: they are left empty here and listed in "gaps" (never guessed). The result is a DRAFT like the model's: a person publishes it.

Local mode is the team's switch (BRIEF_MODE=local in the server's env), once local drafts are at least equal (plan F2); unchanged by default."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence

from . import core as B

MODEL = "local-brief-1"
_R = lambda p: re.compile(p, re.I)  # noqa: E731
ABOUT = _R(r"\b(?:the company|we|it) (?:is|are) (?:engaged|a leading|one of|in the business|primarily|principally)\b|\bengaged in\b|"
           r"\bwe (?:manufacture|produce|provide|offer|operate|serve|make)\b|\bthe company (?:manufactures|produces|provides|offers|operates)\b")
SEGMENT = re.compile(r"\b([A-Z][A-Za-z&/\- ]{2,40}?)\s+(?:segment|business|division)\b")
NOT_A_NAME = {"The", "Our", "This", "Each", "Every", "Its", "Their", "Other", "Reportable", "Operating", "Business", "Primary", "Secondary"}
LEAD = {"The", "Our", "Its", "This", "Their", "In", "For", "Of"}
MAX_ABOUT, MAX_SEGMENTS, MAX_POINTS, MAX_RECENT = 4, 5, 2, 4


def _sentences(page: str) -> List[str]:
    from ..ask.articles_local import sentences
    return [s for s in sentences(page) if not B.ADVICE.search(s)]


def _needle(sentence: str) -> str:
    """A short exact string from the sentence (its first 6 to 8 words) that check() looks for on the page."""
    words = sentence.split()
    return " ".join(words[: min(8, max(6, len(words) // 2))])


def _line(sentence: str, doc: str, page: int) -> Dict[str, Any]:
    return {"text": sentence, "cites": [{"doc": doc, "page": page, "needles": [_needle(sentence)]}]}


def brief(name: str, symbol: str, docs: Sequence[Dict[str, Any]], pages_by_doc: Dict[str, Sequence[str]], today: str,
          parts: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """The brief's JSON from the documents' own sentences. Pure: tested."""
    order = sorted(docs, key=lambda d: (d.get("kind") != "annual_report", d.get("kind") != "presentation"))
    about: List[Dict[str, Any]] = []
    segs: Dict[str, Dict[str, Any]] = {}
    recent: List[Dict[str, Any]] = []
    for d in order:
        pages = pages_by_doc.get(d["key"]) or []
        for i, pg in enumerate(pages, 1):
            for s in _sentences(str(pg or "")):
                if len(about) < MAX_ABOUT and ABOUT.search(s) and all(s != a["text"] for a in about):
                    about.append(_line(s, d["key"], i))
                for m in SEGMENT.finditer(s):
                    words = m.group(1).split()
                    while words and words[0] in LEAD:
                        words = words[1:]
                    nm = " ".join(words)
                    if not words or words[0] in NOT_A_NAME or len(nm) < 3 or not nm[0].isupper():
                        continue
                    seg = segs.get(nm)
                    if seg is None and len(segs) < MAX_SEGMENTS:
                        segs[nm] = {"name": nm, "what": s, "what_cites": _line(s, d["key"], i)["cites"], "points": []}
                    elif seg is not None and len(seg["points"]) < MAX_POINTS and s != seg["what"] and re.search(r"\d", s):
                        seg["points"].append(_line(s, d["key"], i))
        if d.get("kind") != "annual_report" and len(recent) < MAX_RECENT:
            first = next(((s, i) for i, pg in enumerate(pages, 1) for s in _sentences(str(pg or ""))[:1]), None)
            if first:
                recent.append({"date": str(d.get("date") or "")[:10], "title": B.KIND_LABEL.get(d.get("kind"), "Filing"), **_line(first[0], d["key"], first[1])})
    gaps = ["Key figures, the group's companies and the revenue and EBITDA mix are not filled without an AI model: they need tables read with care."]
    if not about:
        gaps.append("No sentence describing the business was found in the documents read.")
    out = {"symbol": symbol, "name": name, "as_of": today, "template": B.TEMPLATE_VERSION, "about": about, "key_figures": [],
           "group": {"as_of": "", "rows": []}, "segments": list(segs.values()), "mix": {"period": "", "ebitda": {"rows": [], "cites": []},
           "revenue": {"rows": [], "basis": "", "cites": []}}, "recent": recent, "gaps": gaps}
    if parts:
        keep = set(parts) | {"symbol", "name", "as_of", "template"}
        out = {k: v for k, v in out.items() if k in keep}
    return out


class LocalProvider:
    """Stands in for the model in local mode: the job fills the template with brief() and never calls generate()."""
    model = MODEL

    @property
    def configured(self) -> bool:
        return True

    async def generate(self, *a, **k) -> str:      # pragma: no cover - never called in local mode
        raise RuntimeError("local mode fills the template from the documents' own sentences; no model is asked")

    async def aclose(self) -> None:
        return None


def mode(env: Optional[Dict[str, str]] = None) -> str:
    import os
    e = os.environ if env is None else env
    return "local" if (e.get("BRIEF_MODE") or "").strip().lower() == "local" else "outside"
