"""What FinLit holds on one company, for a should-I answer whose describing question no card took (row 10 of the owner's 35, the coordinator's
decision of 27 Dec 2026: substance first, the limit last). The company's own cards, each through the card guard: its latest quarter (the results
card) and its P/E against its own past and its peers (the value card). A card that cannot be read is left out; None when neither holds
anything, so the fixed refusal stands. Never a view: these are the same cards any describing question gets."""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, List, Optional

log = logging.getLogger("finlit.ask")
SECONDS = 6.0            # the longest the two cards may take together
# the describing questions the cards are asked, about the page's company ("its"), so no name has to be matched
ASKS = ("What were its latest quarterly results?", "Is it expensive compared with its own history and its peers?")


async def held_facts(gw: Any, store: Any, symbol: str) -> Optional[Dict[str, Any]]:
    """{"text", "sources", "pages"} from the company's results and value cards, in that order, or None."""
    from . import cards, resultscard, valuecards
    sym = (symbol or "").upper()
    if not sym:
        return None

    async def one(make) -> Optional[Dict[str, Any]]:
        try:
            return cards.passes_guard(await make())
        except Exception as e:      # one card not read: the other stands
            log.warning("ask held facts: a card was not read (%s)", type(e).__name__)
            return None
    try:
        got = await asyncio.wait_for(asyncio.gather(one(lambda: resultscard.results_card(gw, store, ASKS[0], sym)),
                                                    one(lambda: valuecards.value_card(gw, ASKS[1], sym))), SECONDS)
    except asyncio.TimeoutError:
        return None
    parts = [c for c in got if c and str(c.get("text") or "").strip()]
    if not parts:
        return None
    sources: List[str] = []
    pages: List[Dict[str, Any]] = []
    for c in parts:
        sources += [s for s in c.get("sources") or [] if s not in sources]
        pages += [p for p in c.get("pages") or [] if p not in pages]
    return {"text": "\n\n".join(str(c["text"]).strip() for c in parts), "sources": sources, "pages": pages[:4]}
