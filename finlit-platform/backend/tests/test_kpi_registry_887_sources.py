"""Task #887 with A14's figure-source contract (docs/finlit-ai/SOURCES.md, task #890 step c): every filed registry cell carries `src` =
{doc, url, page, date, kind}, the document in plain words, its https link, the page and the filed day; a cell whose document cannot be opened
over https has no src (the figure is then written unmarked, never with a wrong source)."""
from __future__ import annotations

from datetime import date

from finlit.kpireg import registry as R
from finlit.kpireg import service as S

LINK = "https://nsearchives.nseindia.com/corporate/ABC_Q2.pdf"


def _v(**kw):
    base = {"id": 1, "symbol": "ABCBANK", "kpi": "gnpa", "period": "Q2 FY27", "period_end": date(2026, 9, 30), "value": 1.24, "unit": "%",
            "basis": "standalone", "source": "rules", "link": LINK, "kind": R.RESULTS, "filed": date(2026, 10, 18), "page": 7, "quote": "line",
            "made_at": None}
    return {**base, **kw}


def test_a_filed_cell_has_its_source_in_the_contracts_shape():
    s = S.src_of(_v(), "ABC Bank")
    assert s == {"doc": "ABC Bank, results for Jul–Sep 2026", "url": LINK, "page": 7, "date": "2026-10-18", "kind": "results"}
    d = S.src_of(_v(kind=R.DECK, period_end=date(2026, 3, 31), page=None), "ABC Bank")
    assert d["doc"] == "ABC Bank, investor presentation for Jan–Mar 2026" and d["page"] is None and d["kind"] == "presentation"
    assert S.src_of(_v(kind=R.CALL), "ABC Bank")["kind"] == "call"
    for s in (s, d):
        assert set(s) == {"doc", "url", "page", "date", "kind"} and len(s["doc"]) <= 160 and s["url"].startswith("https://")


def test_no_source_when_the_document_cannot_be_opened_over_https():
    assert S.src_of(_v(link="http://x/a.pdf"), "ABC Bank") is None
    assert S.src_of(_v(link=None), "ABC Bank") is None and S.src_of(_v(filed=None), "ABC Bank") is None


def test_the_table_cells_carry_it():
    rows = [_v()]
    docs = [{"link": LINK, "symbol": "ABCBANK", "kind": R.RESULTS, "filed": date(2026, 10, 18), "title": None}]
    t = S.table(R.BANKS, [{"symbol": "ABCBANK", "name": "ABC Bank"}], rows, docs, {LINK: "rules"}, date(2026, 12, 20))
    g = t["companies"][0]["kpis"]["gnpa"][0]
    assert g["src"]["doc"] == "ABC Bank, results for Jul–Sep 2026" and g["src"]["page"] == 7
    assert "src" not in t["companies"][0]["kpis"]["casa"][0]                       # a blank has no source, only its reason


def test_a_quote_without_its_label_is_marked():
    assert S.quote_has_label("% of Gross NPAs to Gross Advances 1.24% 1.33% 1.36%") is True
    assert S.quote_has_label("50.58 50.39 47.90 44.65") is False and S.quote_has_label(None) is False
    rows = [_v(quote="50.58 50.39 47.90 44.65")]
    docs = [{"link": LINK, "symbol": "ABCBANK", "kind": R.RESULTS, "filed": date(2026, 10, 18), "title": None}]
    t = S.table(R.BANKS, [{"symbol": "ABCBANK", "name": "ABC Bank"}], rows, docs, {LINK: "rules"}, date(2026, 12, 20))
    assert t["companies"][0]["kpis"]["gnpa"][0]["quoteHasLabel"] is False
