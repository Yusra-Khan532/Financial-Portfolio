"""One reader per family (task #884). Each returns a Reading: the notices it parsed, the rows it refused (with why), or why nothing was read."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from ..store import Notice


@dataclass
class Reading:
    family: str
    state: str                               # ok | refused | not_reachable | failed | waiting
    why: Optional[str] = None
    notices: List[Notice] = field(default_factory=list)
    refused_rows: List[str] = field(default_factory=list)
    links: List[str] = field(default_factory=list)       # the list pages read
    listed: int = 0                                       # rows on the page
