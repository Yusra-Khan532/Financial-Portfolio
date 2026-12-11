"""The one interface every Global Desk source is read through (docs/WORLD.md, Part 22).

An adapter does three things, and nothing else:

    fetch(http, src, since)   asks the source (through world/adapters/http.py: one shared client, per-host caps, conditional requests, the relay
                              when the register says so) and returns what it answered, untouched;
    normalise(raw, src)       turns that answer into canonical Items (below), the same shape whichever source gave them;
    health(row, now)          off / waiting / failing / stale / ok, from the register row the resolver keeps up to date (world/register.py).

`src` is the source's register row (world_sources, or the seed in world/register_data.py): its endpoint, delay class and credit line live there,
never in the adapter, so a moved feed is a one-line change in the register. A paid source later is one more adapter and one more row in the same
fallback group; no page changes.

Every Item carries its source_id, so a stored figure or story always says where it came from, and the page prints that source's name and delay.
Describes; never advises.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .. import register


class SourceError(Exception):
    """The source did not give a usable answer. The message is shown in the Console as the source's last error, so it is written for a person."""


class NoAnswer(SourceError):
    """No answer in time, a refused connection, or an HTTP error (`status`, when the source answered with one; Part 3's robots.txt check reads it)."""

    def __init__(self, message: str = "", status: Optional[int] = None):
        super().__init__(message)
        self.status = status


class BadAnswer(SourceError):
    """It answered, but not with what the adapter reads (the layout changed, an error page, an empty file)."""


@dataclass
class Item:
    """One canonical row. kind "story": key is the story's address, title its headline, value None. kind "value": key is the figure's key
    ("us10y"), value the number, unit its unit. as_of is when the story was published or the date the value is for (UTC)."""
    source_id: str
    kind: str
    key: str
    title: str
    as_of: datetime
    delay: str
    attribution: str
    value: Optional[float] = None
    unit: str = ""
    url: str = ""
    extra: Dict[str, Any] = field(default_factory=dict)

    def to_json(self) -> Dict[str, Any]:
        d = asdict(self)
        d["as_of"] = self.as_of.astimezone(timezone.utc).isoformat()
        if not d["extra"]:
            d.pop("extra")
        return d


class Adapter:
    """Subclass and set `methods` (the register methods it reads, for a generic adapter such as RSS) or `sources` (the source ids it is written
    for). `adapter_for` in world/adapters/__init__.py picks the adapter for a register row: a named source first, then its method."""
    sources: tuple = ()
    methods: tuple = ()
    name = "adapter"

    def accepts(self, src: Dict[str, Any]) -> bool:
        """Whether this adapter can read this register row as it stands (a generic adapter declines a row it cannot use yet)."""
        return True

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        raise NotImplementedError

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        raise NotImplementedError

    def health(self, row: Dict[str, Any], now: Optional[datetime] = None) -> str:
        return register.health(row, now)

    async def collect(self, http, src: Dict[str, Any], since: Optional[datetime] = None) -> List[Item]:
        """fetch then normalise; an answer that gives nothing is a BadAnswer, so the resolver moves on to the next source in the group."""
        raw = await self.fetch(http, src, since)
        try:
            items = self.normalise(raw, src)
        except SourceError:
            raise
        except Exception as e:      # a parser tripping over a changed layout is the source's fault, not the run's
            raise BadAnswer(f"answered, but could not be read ({type(e).__name__})") from e
        if not items:
            raise BadAnswer("answered, but with nothing the desk can use")
        return items

    def item(self, src: Dict[str, Any], **kw: Any) -> Item:
        return Item(source_id=src["id"], delay=src["delay"], attribution=src["attribution"], **kw)
