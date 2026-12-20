"""Mutual fund flows from AMFI's monthly industry report, as FinLit already stores it (mf_industry_months and mf_industry, the `industry` job,
finlit/mf_insights.py): the net inflow of all schemes, of the equity-oriented schemes and the assets under management, each with AMFI's file
link and its release date. Nothing is fetched again: this reads FinLit's own copy."""

from __future__ import annotations

from typing import List

from ..store import Point

FAMILY = "amfi"


async def read(conn, months: int = 24) -> List[Point]:
    rows = await conn.fetch("SELECT month, net_flow, aum, released, source_url FROM mf_industry_months WHERE status = 'ok' "
                            "ORDER BY month DESC LIMIT $1", months)
    eq = {r["month"]: r["net"] for r in await conn.fetch(
        "SELECT month, sum(net_flow) AS net FROM mf_industry WHERE grp = 'equity' AND month = ANY($1::date[]) GROUP BY month",
        [r["month"] for r in rows])}
    out: List[Point] = []
    for r in rows:
        link = r["source_url"] or "https://www.amfiindia.com/research-information/amfi-monthly"
        chk = "AMFI's own totals row"
        if r["net_flow"] is not None:
            out.append(Point("mf_net_flow", r["month"], round(float(r["net_flow"]), 2), link, r["released"], chk))
        if r["aum"] is not None:
            out.append(Point("mf_aum", r["month"], round(float(r["aum"]), 2), link, r["released"], chk))
        if eq.get(r["month"]) is not None:
            out.append(Point("mf_equity_net_flow", r["month"], round(float(eq[r["month"]]), 2), link, r["released"],
                             "the equity-oriented rows added up"))
    return out
