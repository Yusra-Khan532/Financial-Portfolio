"""Concall summaries without an outside model (FinLit AI plan F3, the owner's no-outside-AI direction of 18 Dec 2026).

The Concall Monitor's summary (concall/api.py _write_summary) asks the FinLit AI model for 4 to 8 headings of page-cited points. Without the model
key it answered 503 ("AI summaries are not switched on yet"). This writes a summary in the same Markdown shape ("## heading", "- point (p. N)")
from the document's checked article: the model's article (task #620) when FinLit has one, else the local article written from the document's
own sentences (ask/articles_local.py). Every point is then a sentence the company filed (or the model's checked point), on the page it cites, so
nothing in it is written by anyone. Shown as written "from the document's own sentences, without an AI model"."""
from __future__ import annotations

from typing import Any, Dict, Optional, Sequence

NOTE = "Written from the document's own sentences, without an AI model."
MAX_PER_HEADING = 4


def from_article(article: Dict[str, Any], kind: str) -> str:
    """The Markdown summary of a checked article. Pure: tested. Empty when the article has no point."""
    from ..ask.articles import LABEL
    labels = LABEL.get(kind, LABEL["Investor presentation"])
    lines = []
    for key, pts in (article.get("sections") or {}).items():
        if not pts:
            continue
        lines.append("## " + labels.get(key, key).split(":")[0].strip())
        for p in pts[:MAX_PER_HEADING]:
            text = " ".join(str(p.get("point") or "").split()).rstrip(" .")
            if text:
                lines.append(f"- {text}. (p. {int(p.get('page') or 0)})")
    return "\n".join(lines) if any(line.startswith("- ") for line in lines) else ""


async def summary(store: Any, link: str, kind: str, pages: Sequence[Any]) -> Optional[str]:
    """The local summary of one document: from its checked model article when FinLit has one, else from its own sentences. None when neither
    gives a point."""
    import json
    akind = "Call transcript" if kind == "transcript" else "Investor presentation"
    art = None
    try:
        async with store.pool.acquire() as conn:
            v = await conn.fetchval("SELECT article FROM doc_articles WHERE link = $1 AND status = 'ok'", link)
        art = (json.loads(v) if isinstance(v, str) else v) if v else None
    except Exception:
        art = None
    text = from_article(art, akind) if art else ""
    if not text:
        from ..ask.articles_local import write
        local, _ = write(akind, pages)
        text = from_article(local, akind)
    return text or None
