"""One reader per family (task #826, A9). Each returns a Reading: the points it checked, the link and date, or the reason nothing was read."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional

from ..store import Point

_MON = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), start=1)}
INDIAN = r"\d{1,3}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+|\d+"


def num(s: str) -> float:
    return float(s.replace(",", ""))


def mon(word: str) -> Optional[int]:
    return _MON.get(word[:3].lower())


@dataclass
class Reading:
    family: str
    state: str                               # ok | refused | not_reachable | failed | waiting
    why: Optional[str] = None
    points: List[Point] = field(default_factory=list)
    link: Optional[str] = None
    month: Optional[date] = None
    seen: List[str] = field(default_factory=list)
    detail: dict = field(default_factory=dict)


def strip_html(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", t)))
