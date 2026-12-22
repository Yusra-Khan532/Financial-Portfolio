"""Task #923: the XBRL probe and parser (finlit/resultsread/xbrl.py). No live calls: a fake transport stands in for the exchange."""
import asyncio

import httpx

from finlit.resultsread import xbrl as RX

XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<xbrli:xbrl xmlns:xbrli="http://www.xbrl.org/2003/instance" xmlns:in-bse-fin="http://www.bseindia.com/xbrl/fin/2020-03-31/in-bse-fin"
  xmlns:xbrldi="http://xbrl.org/2006/xbrldi">
 <xbrli:context id="OneD"><xbrli:entity><xbrli:identifier scheme="x">ITC</xbrli:identifier></xbrli:entity>
  <xbrli:period><xbrli:startDate>2026-04-01</xbrli:startDate><xbrli:endDate>2026-06-30</xbrli:endDate></xbrli:period></xbrli:context>
 <xbrli:context id="OneI"><xbrli:entity><xbrli:identifier scheme="x">ITC</xbrli:identifier></xbrli:entity>
  <xbrli:period><xbrli:instant>2026-06-30</xbrli:instant></xbrli:period></xbrli:context>
 <xbrli:context id="Seg"><xbrli:entity><xbrli:identifier scheme="x">ITC</xbrli:identifier><xbrli:segment>
  <xbrldi:explicitMember dimension="in-bse-fin:SegmentsAxis">in-bse-fin:FMCGMember</xbrldi:explicitMember></xbrli:segment></xbrli:entity>
  <xbrli:period><xbrli:startDate>2026-04-01</xbrli:startDate><xbrli:endDate>2026-06-30</xbrli:endDate></xbrli:period></xbrli:context>
 <xbrli:unit id="INR"><xbrli:measure>iso4217:INR</xbrli:measure></xbrli:unit>
 <in-bse-fin:RevenueFromOperations contextRef="OneD" unitRef="INR" decimals="-5">267944700000</in-bse-fin:RevenueFromOperations>
 <in-bse-fin:ProfitBeforeTax contextRef="OneD" unitRef="INR" decimals="-5">47594100000</in-bse-fin:ProfitBeforeTax>
 <in-bse-fin:SegmentRevenue contextRef="Seg" unitRef="INR" decimals="-5">218655000000</in-bse-fin:SegmentRevenue>
 <in-bse-fin:NameOfCompany contextRef="OneI">ITC Limited</in-bse-fin:NameOfCompany>
</xbrli:xbrl>"""


def test_facts_gives_each_number_with_its_period_unit_and_dimensions():
    got = RX.facts(XML)
    assert got["contexts"] == 3 and got["textFacts"] == 1
    rev = next(f for f in got["facts"] if f["tag"] == "RevenueFromOperations")
    assert rev["value"] == 267944700000 and rev["end"].isoformat() == "2026-06-30" and rev["decimals"] == "-5" and rev["unit"] == "iso4217:INR"
    seg = next(f for f in got["facts"] if f["tag"] == "SegmentRevenue")
    assert seg["dims"] == ["SegmentsAxis=in-bse-fin:FMCGMember"]


def test_xbrl_links_takes_the_xml_links_of_the_list():
    rows = [{"symbol": "ITC", "xbrl": "https://nsearchives.nseindia.com/corporate/xbrl/A_1.xml", "pdf": "https://x/y.pdf"},
            {"xbrl": "https://nsearchives.nseindia.com/corporate/xbrl/A_0.xml"}, {"xbrl": "-"}]
    assert RX.xbrl_links(rows) == ["https://nsearchives.nseindia.com/corporate/xbrl/A_1.xml", "https://nsearchives.nseindia.com/corporate/xbrl/A_0.xml"]
    assert RX.xbrl_links({"data": rows[:1]}) == ["https://nsearchives.nseindia.com/corporate/xbrl/A_1.xml"]


async def _nosleep(_s):
    return None


def _run(handler, symbols=("ITC",), budget=15):
    return asyncio.run(RX.probe(list(symbols), budget=budget, transport=httpx.MockTransport(handler), relay=None, sleep=_nosleep))


def test_the_probe_reads_the_list_and_the_newest_file_once_and_writes_nothing():
    asked = []

    def handler(req):
        asked.append(str(req.url).split("?")[0])
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path == "/api/corporates-financial-results":
            return httpx.Response(200, json=[{"xbrl": "https://nsearchives.nseindia.com/corporate/xbrl/ITC_1.xml"}])
        if req.url.path.endswith(".xml"):
            return httpx.Response(200, content=XML)
        return httpx.Response(200, text="home")

    res = _run(handler)
    assert res["status"] == "ok" and res["writes"] == 0 and res["stoppedAt"] is None
    itc = res["companies"]["ITC"]
    assert itc["listStatus"] == 200 and itc["xbrlStatus"] == 200 and itc["facts"] == 3 and "ProfitBeforeTax" in itc["tags"]
    assert any(s.startswith("RevenueFromOperations 2026-04-01..2026-06-30 2.67945e+11") for s in itc["sample"])
    assert sum(1 for a in asked if a.endswith(".xml")) == 1 and all("bseindia" not in a for a in asked)


def test_the_probe_stops_at_the_first_refusal_and_never_retries_a_429():
    calls = []

    def handler(req):
        calls.append(req.url.path)
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.url.path == "/api/corporates-financial-results":
            return httpx.Response(429)
        return httpx.Response(200, text="home")

    res = _run(handler, symbols=("ITC", "WIPRO"))
    assert res["status"] == "stopped" and "429" in res["stoppedAt"]
    assert calls.count("/api/corporates-financial-results") == 1 and "WIPRO" not in res["companies"]


def test_a_403_or_a_dropped_connection_stops_it_too():
    def refuse(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(403)
    assert _run(refuse)["status"] == "stopped"

    def reset(req):
        raise httpx.ConnectError("reset")
    res = _run(reset)
    assert res["status"] == "stopped" and res["requests"] == 1


def test_the_worker_command_is_read_only_and_capped():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "finlit" / "worker.py").read_text(encoding="utf-8")
    body = src[src.index('if args.cmd == "results-xbrl-probe"'):src.index('if args.cmd == "results-reader-check"')]
    assert "Store.connect" not in body and "args.symbols[:5]" in body and "min(args.budget, 30)" in body


def test_an_entity_bomb_is_refused_not_expanded():
    import pytest
    bomb = b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;">]><x>&b;</x>'
    with pytest.raises(Exception):
        RX.facts(bomb)
