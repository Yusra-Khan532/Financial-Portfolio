"""FinLit AI's tool for official monthly data (FinLit AI plan A9 part 2, task #842): get_official_monthly_data.

It reads the public routes /api/alt-data and /api/alt-data/industry/{doc_id} (finlit/altdata/api.py) through the gateway: GST collections (the GST
Network's monthly release), vehicle registrations (FADA's monthly retail data, compiled from VAHAN), mutual fund flows (AMFI), each by month with
its official link and date, the latest month's change on the month before and a year before; and each source's state, so an answer about UPI
says why FinLit does not hold it (the publishers refuse automated readers) instead of guessing a figure.
"""
from __future__ import annotations

from typing import Any, Dict, List

from ..mcp.gateway import Gateway, ToolError
from ..mcp.tools import Out, Tool

TOPICS = {"gst": "gst", "vehicles": "vehicles", "mutual_funds": "amfi", "upi": "upi"}
SOURCE = ("Official monthly releases kept by FinLit with each link and date: the GST Network's GST revenue release, FADA's vehicle retail data "
          "(compiled from VAHAN's registrations), AMFI's monthly industry report; each release checked by its own sums before it is kept")
RULE = ("Give each figure with its month, unit and source exactly as given, and the change on the month before or a year before only as given. "
        "Describe; never forecast, never say what a figure means for a share or a sector's price. If a source's state is refused or waiting, say so "
        "with its reason and give no figure for it.")
MONTHS = 13


def _series(s: Dict[str, Any]) -> Dict[str, Any]:
    pts = s.get("points") or []
    return {"key": s.get("key"), "label": s.get("label"), "unit": s.get("unit"), "latest": s.get("latest"), "changeOnMonth": s.get("mom"),
            "changeOnYear": s.get("yoy"), "months": [{"month": p["month"], "value": p["value"]} for p in pts[:MONTHS]],
            "link": (s.get("latest") or {}).get("link")}


async def get_official_monthly_data(gw: Gateway, a: Dict[str, Any]) -> Out:
    topic = str(a.get("topic") or "").strip().lower()
    doc = str(a.get("industry_doc") or "").strip()
    if doc:
        data = await gw.json(f"/api/alt-data/industry/{doc}", subject="The official monthly data")
        route = f"/api/alt-data/industry/{doc}"
        families = (data or {}).get("families") if isinstance(data, dict) else None
    else:
        data = await gw.json("/api/alt-data", subject="The official monthly data")
        route = "/api/alt-data"
        families = (data or {}).get("families") if isinstance(data, dict) else None
    if not isinstance(data, dict):
        raise ToolError("The official monthly data could not be read just now.")
    series: List[Dict[str, Any]] = data.get("series") or []
    fam = TOPICS.get(topic)
    if fam:
        series = [s for s in series if s.get("family") == fam]
    out: Dict[str, Any] = {"series": [_series(s) for s in series if s.get("latest")]}
    missing = [s.get("label") for s in series if not s.get("latest")]
    if missing:
        out["notHeld"] = missing
    if families:
        out["sources"] = {k: {"name": v.get("name"), "state": v.get("state"), "why": v.get("why"), "lastMonth": v.get("lastMonth")}
                          for k, v in families.items() if not fam or k == fam}
    as_of = max((s["latest"]["month"] for s in out["series"]), default=None)
    return Out(out, as_of=as_of, source=SOURCE, routes=[route], notes=[RULE])


TOOL = Tool("get_official_monthly_data", "Official monthly data",
            "India's official monthly activity figures as published: GST collections (gross, domestic, imports, refunds, net; Rs crore), vehicle "
            "registrations by category (two-wheelers, passenger and commercial vehicles, three-wheelers, tractors, construction equipment; units), "
            "and mutual fund flows (net inflow of all and of equity schemes, assets; Rs crore), each by month with its link, the change on the month "
            "before and a year before; and why UPI figures are not held. Either a topic, or a Learn industry's doc id for the series that describe "
            "that industry (vehicles for automobiles, fund flows for asset managers).",
            {"topic": {"type": "string", "enum": sorted(TOPICS), "description": "Which figures: gst, vehicles, mutual_funds or upi."},
             "industry_doc": {"type": "string", "pattern": "^(A-[IB]-[a-z0-9-]{3,160}|B[0-9]{2})$",
                              "description": "A Learn doc id: an industry or sub-industry (e.g. 'A-I-automobile-and-auto-components--automobiles') or an "
                                             "economy document (e.g. 'B11' GST collections)."}},
            get_official_monthly_data)
DOING = {"get_official_monthly_data": "Reading the official monthly data"}
