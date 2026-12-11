"""Global Desk source adapters (docs/WORLD.md, Part 22). adapter_for(row) gives the adapter that reads a register row, or None when that source
has no adapter yet (its part has not been built). A source written for by name wins over a generic adapter for its method.

Built so far:
    feeds.FeedAdapter         every "rss" / "atom" source with a fixed address (central banks, regulators, ministries, wires, media)
    us_rates.FedH15Adapter    fed-h15 (US 2-year and 10-year yields), group rates-us, first
    us_rates.TreasuryAdapter  treasury-yield-curve, group rates-us, second
    official.*                Part 3 (task #578): the official sources that are not a plain feed: the Federal Register (both lists), SEC 8-Ks,
                              NSE's feeds, BSE's notices, PIB (feed plus each release's time), OFAC's recent actions and the PBoC (pages)
    media.*                   Part 4 (task #587): the media lane's aggregators, Google News search feeds (D16) and Currents
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .base import Adapter, BadAnswer, Item, NoAnswer, SourceError
from .feeds import FeedAdapter
from .media import CurrentsAdapter, GoogleNewsAdapter
from .official import (BseNoticesAdapter, FedRegisterAdapter, NseFeedAdapter, OfacActionsAdapter, PbocAdapter, PibAdapter,
                       SecFilingsAdapter)
from .us_rates import FedH15Adapter, TreasuryAdapter

ADAPTERS: List[Adapter] = [FedH15Adapter(), TreasuryAdapter(), FedRegisterAdapter(), SecFilingsAdapter(), NseFeedAdapter(), BseNoticesAdapter(),
                           PibAdapter(), OfacActionsAdapter(), PbocAdapter(), GoogleNewsAdapter(), CurrentsAdapter(), FeedAdapter()]
_BY_SOURCE = {sid: a for a in ADAPTERS for sid in a.sources}
_BY_METHOD = {m: a for a in ADAPTERS for m in a.methods}


def adapter_for(row: Dict[str, Any]) -> Optional[Adapter]:
    ad = _BY_SOURCE.get(row.get("id", "")) or _BY_METHOD.get(row.get("method", ""))
    return ad if ad is not None and ad.accepts(row) else None


__all__ = ["ADAPTERS", "Adapter", "BadAnswer", "Item", "NoAnswer", "SourceError", "adapter_for"]
