"""Rule-based readers, one per free official source family (no outside AI model). Each returns a Reading: the figures it read, each with its link,
period and exact quote, the names the source gave that the register does not hold (never guessed), and the SHA-256 of the bytes it read."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from ..store import Figure


@dataclass
class Reading:
    family: str
    period: Optional[str] = None
    link: Optional[str] = None
    sha: Optional[str] = None
    figures: List[Figure] = field(default_factory=list)
    unmatched: List[str] = field(default_factory=list)
    listed: List[str] = field(default_factory=list)          # names the source gave for companies FinLit holds as listed (not stored here)
    totals: List[Tuple[str, Figure]] = field(default_factory=list)   # (industry document, official total) pairs (unlisted_industry_total)
    note: str = ""
    partial: bool = False                                      # part of the source was refused by the reader's checks (the note says what)
    seen: List[str] = field(default_factory=list)              # documents tried this run, read or refused (unlisted_source.seen_links)
    cins: Dict[str, str] = field(default_factory=dict)        # register key -> CIN printed in the source (offer documents)
    unchanged: bool = False                                    # the source's newest document is the one read last time: nothing new to read


def sha(data: bytes | str) -> str:
    return hashlib.sha256(data.encode() if isinstance(data, str) else data).hexdigest()
