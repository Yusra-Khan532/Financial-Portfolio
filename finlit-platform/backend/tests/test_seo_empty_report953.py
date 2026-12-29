"""Task #953 (search audit of 28 Dec 2026): a company whose stored report holds no figure at all says why, as a company without a report does. The shape
is the live report of one BSE company, read on 28 Dec 2026: every statement empty, no price, no ratio. Figures and names here are made up."""
import copy
import json
from datetime import datetime, timezone

import pytest

from finlit import seo, seofacts
from test_seo import BASE
from test_seo_company import sections
from test_seo_facts663 import score_row

T0 = {"unit": "Cr", "periods": [], "periodEnds": [], "rows": {}}


def empty(statement="consolidated"):
    return {"summary": {"meta": {"symbol": "EMPTY", "statement": statement, "generatedAt": "2026-12-27T10:48:09+00:00"},
                        "profile": {"name": "Example Dress Ltd", "bse": "500009", "sector": "Garments", "industry": "Textiles", "marketCapCr": 0.0},
                        "quote": {"price": None, "high52": None, "low52": None, "marketCapCr": None, "asOf": None}, "keyMetrics": [],
                        "dataQuality": {"missing": ["quote"], "statement": statement}},
            "financials": {"yearly": {k: dict(T0) for k in ("pl", "bs", "cf")}, "quarterly": {"pl": dict(T0)}},
            "peers": {"items": [{"symbol": "PEERA", "name": "Peer A Ltd"}]}}


class Conn:
    def __init__(self, reports=None, kept=None, score=None, load=("ok", 27)):
        self.reports, self.kept, self.score, self.load = reports or {}, kept or {}, score, load

    async def fetch(self, q, *_a):
        if "FROM snapshots" in q:
            return [{"statement": st, "section": k, "body": json.dumps(v)} for st, rep in self.reports.items() for k, v in rep.items()]
        return [{"statement": st, "facts": json.dumps(f)} for st, f in self.kept.items()]

    async def fetchrow(self, q, *_a):
        if "FROM scores" in q:
            return self.score
        return self.load and {"status": self.load[0], "started_at": datetime(2026, 12, self.load[1], 10, 0, tzinfo=timezone.utc)}


async def facts(**kw):
    return (await seofacts.company_facts(Conn(**kw), "EMPTY", True))[0]


async def test_an_empty_report_counts_as_none_and_the_reason_is_given():
    assert await facts(reports={"consolidated": empty()}, kept={"consolidated": seofacts.build(empty())}) is None
    why = await seofacts.why_none(Conn(), "EMPTY")
    assert why == "its last load, on 27 Dec 2026, brought no figures that this page can show."
    page = seo.render_company(BASE, "EMPTY", "Example Dress Ltd", "Garments", {"missing": why})
    assert "No figures are shown for Example Dress yet: its last load, on 27 Dec 2026" in page.body and page.robots == "index"
    assert "did not pass" in await seofacts.why_none(Conn(load=("rejected", 27)), "EMPTY")      # the other reasons as before
    assert await seofacts.why_none(Conn(load=None), "EMPTY") == "its statements have not been loaded yet."


async def test_the_page_then_takes_what_a_company_without_a_report_takes():
    full = seofacts.build(sections())
    assert await facts(reports={"consolidated": empty()}, kept={"consolidated": seofacts.build(empty()), "standalone": full}) == full
    assert (await facts(reports={"consolidated": empty()}, score=score_row()))["metrics"]["pe"]["v"] == 18.4
    other = await facts(reports={"consolidated": empty(), "standalone": sections()})
    assert other == seofacts.build(sections()), "the report of the other basis holds the figures"


def one(path, value):
    s = empty()
    at = s
    for k in path[:-1]:
        at = at.setdefault(k, {})
    at[path[-1]] = value
    return s


@pytest.mark.parametrize("name,report", [
    ("a price", one(("summary", "quote", "price"), 12.5)),
    ("a ratio of zero", one(("summary", "keyMetrics"), [{"key": "debt_to_equity", "value": 0.0, "period": "TTM"}])),
    ("a revenue of zero", one(("financials", "quarterly", "pl"), {"periods": ["a", "b", "c", "d", "e"], "rows": {"revenue": [None] * 4 + [0.0]}})),
    ("two years, too few for the page's tables", one(("financials", "yearly", "pl"), {"periods": ["FY25", "FY26"], "rows": {"revenue": [None, 3.2]}})),
    ("the owners", one(("ownership",), {"asOf": "Sep 2026", "periods": ["Sep 2026"], "series": {"promoters": [60.0]}})),
    ("a dividend", one(("events",), {"dividendsByFY": {"periods": ["FY26"], "dps": [1.0], "endedFY": "FY26"}})),
])
async def test_one_real_figure_keeps_the_report(name, report):
    before = seofacts.build(copy.deepcopy(report))
    assert await facts(reports={"consolidated": report}) == before, name


async def test_a_full_report_is_read_as_before():
    assert await facts(reports={"consolidated": sections(), "standalone": empty("standalone")}) == seofacts.build(sections())


@pytest.mark.parametrize("source", ["stored report", "kept record", "score row", "kept record beside an empty report"])
async def test_a_company_with_a_settled_share_count_keeps_its_figures_held_back(monkeypatch, source):
    """Task #935 lays its guard on every way the page's facts are read; taking the kept record or the score row for an empty report must not lose it."""
    from datetime import date
    from finlit import settled_shares as SS
    monkeypatch.setattr(SS, "ROWS", {"EMPTY": SS.Settled(full=10_00_00_000, day=date(2026, 12, 4), until=date(2999, 1, 1), link="https://example.com/filing.pdf")})
    full = seofacts.build(sections())
    assert full["metrics"].get("pe") and full.get("high52"), "the figures are there to hold back"
    kw = {"stored report": {"reports": {"consolidated": sections()}}, "kept record": {"kept": {"consolidated": full}}, "score row": {"score": score_row()},
          "kept record beside an empty report": {"reports": {"consolidated": empty()}, "kept": {"consolidated": full}}}[source]
    f = await facts(**kw)
    assert not {"pe", "pb"} & {k for k, m in f["metrics"].items() if m.get("v") is not None}
    if source != "stored report":
        assert "high52" not in f and f["metrics"]["market_cap"] == {"v": round(f["price"] * 10_00_00_000 / 1e7, 2), "p": "Today"}
