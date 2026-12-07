"""US Treasury yields, fallback group "rates-us" (docs/WORLD.md, Part 22): the Federal Reserve Board's H.15 first, the US Treasury's own daily
par yield curve second. Both give the 2-year and 10-year yields (the same numbers on every day both publish; checked on 296 days, 3 Dec 2026).
The parsers are the shared world series' (world/series.py, also the Trading Lab's), so the readers can never disagree about a file.

Each figure is one Item: key "us10y" / "us2y", the latest day's yield in percent, with the previous published day's in extra.
"""
from __future__ import annotations

import asyncio
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from ..series import FRB_PACKAGES, FRB_RETRY_S, FRB_TRIES, parse_frb, parse_treasury
from .base import Adapter, BadAnswer, Item, NoAnswer

FIGURES = {"us10y": ("US 10-year Treasury yield", "RIFLGFCY10_N.B", "10 Yr"), "us2y": ("US 2-year Treasury yield", "RIFLGFCY02_N.B", "2 Yr")}
LOOKBACK_D = 14          # enough days to hold the latest two published days across a long holiday


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _items(adapter: Adapter, src: Dict[str, Any], series: Dict[str, Dict[date, float]], col: int) -> List[Item]:
    out: List[Item] = []
    for key, spec in FIGURES.items():
        pts = series.get(spec[col]) or {}
        if not pts:
            continue
        days = sorted(pts)
        last = days[-1]
        extra = {"prev": pts[days[-2]], "prevDate": days[-2].isoformat()} if len(days) > 1 else {}
        out.append(adapter.item(src, kind="value", key=key, title=spec[0], value=pts[last], unit="%",
                                as_of=datetime(last.year, last.month, last.day, tzinfo=timezone.utc), url=src["homepage"], extra=extra))
    return out


class FedH15Adapter(Adapter):
    sources = ("fed-h15",)
    name = "Federal Reserve Board data download (H.15)"

    def url(self, src: Dict[str, Any], first: date, last: date) -> str:
        release, series = FRB_PACKAGES["h15_tcm"]
        # Written out by hand: the Board's server needs the dates' slashes as they are (an encoded %2F gives an empty file).
        return (f"{src['endpoint']}?rel={release}&series={series}&lastobs=&from={first.strftime('%m/%d/%Y')}&to={last.strftime('%m/%d/%Y')}"
                "&filetype=csv&label=include&layout=seriescolumn&type=package")

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        # The Board answers a date range it has not built yet with an empty page while it builds the file (28 Nov 2026; seen again on 6 Dec
        # 2026 from this adapter's first live check), so it is asked again, as the Lab's global-cues job does: FRB_TRIES times, FRB_RETRY_S apart.
        today = _today()
        url = self.url(src, today - timedelta(days=LOOKBACK_D), today)
        for attempt in range(FRB_TRIES):
            text = (await http.get(url, conditional=False)).text
            if text.strip():
                return text
            if attempt < FRB_TRIES - 1:
                await asyncio.sleep(FRB_RETRY_S)
        raise BadAnswer(f"answered with an empty file {FRB_TRIES} times (the Board was still building it)")

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        cols = parse_frb(raw)
        if not cols:
            raise BadAnswer("answered, but not with the H.15 CSV")
        return _items(self, src, cols, 1)


class TreasuryAdapter(Adapter):
    sources = ("treasury-yield-curve",)
    name = "US Treasury daily par yield curve"

    async def fetch(self, http, src: Dict[str, Any], since: Optional[datetime]) -> Any:
        today = _today()
        early = today.month == 1 and today.day <= LOOKBACK_D        # early January: last year's file holds the previous days (and this year's may not exist yet)
        texts: List[str] = []
        for year in ((today.year, today.year - 1) if early else (today.year,)):
            try:
                texts.append((await http.get(src["endpoint"].format(year=year), relay=bool(src.get("relay")))).text)
            except NoAnswer:
                if not early or (year == today.year - 1 and not texts):
                    raise
        return texts[0] + "".join("\n" + t.split("\n", 1)[-1] for t in texts[1:])

    def normalise(self, raw: Any, src: Dict[str, Any]) -> List[Item]:
        cols = parse_treasury(raw)
        if not cols:
            raise BadAnswer("answered, but not with the yield curve CSV")
        return _items(self, src, cols, 2)
