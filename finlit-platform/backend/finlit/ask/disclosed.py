"""Task #559 (the 6 Dec head-to-head, prompt S10): before an answer that says a company's documents do not give a figure stands, the investor
presentation, the results filing and the call transcript of that period are each searched on every page for the question's key terms.

`says_not_given(text)` finds an answer that says a figure is not disclosed (not given, not broken out, could not be found ...). The API
(ask/api.disclosed_checked) then reads the three documents with read_company_document (every page searched: pages.key_terms, termsOnPages).
When any of them names the key terms, `found(results)` lists where, and `retry_note` asks the model once to answer again from those pages;
`pointer` is the line added under the answer when there is no time left for that. Pure functions; no model, no reads.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

DOCS = ("investor_presentation", "results_filing", "call_transcript")
CHECK_CHARS = 4000          # each document's room in the check (three are read together)
NOT_GIVEN = re.compile(
    r"\b(?:(?:is|are|was|were|has|have)\s+not\s+(?:been\s+)?(?:disclosed|given|provided|reported|published|shared|broken\s+(?:out|down)|available|mentioned)"
    r"|(?:not|never)\s+(?:separately\s+)?(?:disclosed|broken\s+(?:out|down))"
    r"|does(?:n't|\s+not)\s+(?:give|disclose|provide|report|break\s+(?:out|down)|show|include|contain|mention)"
    r"|do(?:n't|\s+not)\s+(?:give|disclose|provide|report|break\s+(?:out|down)|show|include|contain|mention)"
    r"|(?:could|can)(?:n't|\s+not)\s+(?:find|locate|see)"
    r"|no\s+(?:such\s+|separate\s+)?(?:breakdown|disclosure|figures?|data|table)\s+(?:is|was|were|are|in|on|for)"
    r"|not\s+in\s+the\s+(?:filing|presentation|transcript|document|results))", re.I)
KIND_NAME = {"investor_presentation": "investor presentation", "results_filing": "results filing", "call_transcript": "call transcript"}


def says_not_given(text: str) -> bool:
    return bool(NOT_GIVEN.search(text or ""))


def documents_read(calls: List[Tuple[str, Dict[str, Any]]]) -> List[str]:
    return [str((a or {}).get("document") or "investor_presentation") for n, a in calls if n == "read_company_document" and isinstance(a, dict)]


def parse(result_text: str) -> Optional[Dict[str, Any]]:
    """A read_company_document tool result (the envelope's JSON text) -> its data, or None."""
    try:
        env = json.loads(result_text)
    except (TypeError, ValueError):
        return None
    d = env.get("data") if isinstance(env, dict) else None
    return d if isinstance(d, dict) else None


def found(results: List[Tuple[str, Dict[str, Any]]]) -> List[Tuple[str, Dict[str, Any]]]:
    """The documents (kind, data) whose pages name a key term of the question."""
    return [(k, d) for k, d in results if any(d.get("termsOnPages", {}).values())]


def _where(kind: str, d: Dict[str, Any]) -> str:
    terms = "; ".join(f"\"{t}\" on page{'s' if len(p) > 1 else ''} {', '.join(map(str, p[:6]))}" for t, p in d.get("termsOnPages", {}).items() if p)
    return f"the {KIND_NAME.get(kind, kind)} ({d.get('title') or ''}, filed {d.get('filed') or '?'}, {d.get('link') or ''}): {terms}"


def retry_note(hits: List[Tuple[str, Dict[str, Any]]], texts: List[str]) -> str:
    where = "\n".join(f"- {_where(k, d)}" for k, d in hits)
    return ("Check before this answer is sent: it says a figure is not disclosed, but these documents name the question's key terms:\n"
            f"{where}\nTheir pages are below (read_company_document, every page searched). Answer again from them: give each figure with its "
            "page, the document and its date. If none of these pages gives a figure, write exactly \"I could not find this in the documents I read.\" and name "
            "the documents with their dates; never say that a document does not print, disclose or mention it.\n\n" + "\n\n".join(texts))


def pointer(hits: List[Tuple[str, Dict[str, Any]]]) -> str:
    return "\n\n" + "\n".join(f"Also see {_where(k, d)}." for k, d in hits)
