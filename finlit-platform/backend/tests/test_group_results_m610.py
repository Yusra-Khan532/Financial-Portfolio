"""M6-10 (h2h run 6: "Which IT services companies grew revenue fastest in the latest quarter, and which shrank?", fail, no card; B3, 23 Dec 2026):
FinLit's results page holds every declared company's latest quarter with its revenue growth on a year earlier. The card names an NSE group's
fastest revenue growers and the companies whose revenue shrank, from the results filed so far, each with its revenue, growth and declaration
date; how many of the group have declared; plainly "none shrank" when none did. A plan without the results figures gets no card."""
from __future__ import annotations

import pytest

from finlit.ask import cards, groupresults as GR

M6_10 = "Which IT services companies grew revenue fastest in the latest quarter, and which shrank?"
QUARTER = {"fiscal": "Q2 FY27", "label": "Jul to Sep 2026", "periodEnd": "2026-09-30"}


def _row(sym, name, rev, yoy, day="2026-10-15"):
    return {"symbol": sym, "name": name, "date": day, "revenue": rev, "revenueYoY": yoy, "hasNumbers": True, "status": "declared"}


ROWS = [_row("TCS", "Tata Consultancy Services Ltd", 65799.0, 2.4, "2026-10-09"), _row("INFY", "Infosys Ltd", 44490.0, 8.6, "2026-10-16"),
        _row("HCLTECH", "HCL Technologies Ltd", 31942.0, 10.7), _row("WIPRO", "Wipro Ltd", 22697.0, -1.3, "2026-10-17"),
        _row("TECHM", "Tech Mahindra Ltd", 13995.0, 3.5), _row("LTIM", "LTIMindtree Ltd", 10394.0, 7.6),
        _row("MPHASIS", "Mphasis Ltd", 3902.0, -0.4), _row("COFORGE", "Coforge Ltd", 3062.0, 31.2),
        _row("RELIANCE", "Reliance Industries Ltd", 230000.0, 12.0)]                     # not an IT company: never in the card
IT = {"TCS", "INFY", "HCLTECH", "WIPRO", "TECHM", "LTIM", "MPHASIS", "COFORGE", "PERSISTENT"}   # PERSISTENT: not declared yet


@pytest.mark.parametrize("q, label", [(M6_10, "IT companies"), ("Which private banks grew revenue fastest last quarter?", "private sector banks"),
                                      ("Which cement companies' sales fell in the latest quarter?", "cement companies"),
                                      ("Fastest growing pharma companies by revenue this quarter", "pharmaceutical companies")])
def test_a_groups_revenue_growth_in_the_latest_quarter_is_asked(q, label):
    a = GR.asks_group_growth(q)
    assert a is not None and a[2] == label, q


@pytest.mark.parametrize("q", ["Which IT companies will grow fastest next year?", "Should I buy the fastest growing IT company?",
                               "How did TCS's revenue grow in the latest quarter?", "Which IT companies grew revenue fastest over five years?",
                               "Why did IT companies' revenue shrink?", "Which IT companies have the highest US revenue share?"])
def test_anything_else_is_not_this_card(q):
    assert GR.asks_group_growth(q) is None, q


def test_m6_10_fastest_and_shrank_each_with_its_figures():
    c = GR.card(ROWS, IT, "IT companies", QUARTER)
    lines = c["text"].splitlines()
    assert lines[0] == ("Revenue growth of IT companies in Q2 FY27 (Jul to Sep 2026), on the same quarter a year earlier, from the results declared so far "
                        "(FinLit results page):")
    assert lines[1] == "- Fastest: Coforge Ltd +31.2% (revenue ₹3,062 Cr, declared 15 Oct 2026) [results filing, FinLit results page]"
    assert [l.split(":")[1].split("+")[0].strip() for l in lines[1:6]] == ["Coforge Ltd", "HCL Technologies Ltd", "Infosys Ltd", "LTIMindtree Ltd",
                                                                          "Tech Mahindra Ltd"]
    assert "- Shrank: Wipro Ltd -1.3% (revenue ₹22,697 Cr, declared 17 Oct 2026) [results filing, FinLit results page]" in lines
    assert "- Shrank: Mphasis Ltd -0.4% (revenue ₹3,902 Cr, declared 15 Oct 2026) [results filing, FinLit results page]" in lines
    assert lines[-1] == "- 8 of the 9 IT companies FinLit classifies have declared this quarter so far. [FinLit results page]"
    assert "Reliance" not in c["text"] and c["kind"] == "group_results" and c["pages"] == [{"to": "/results/quarter", "label": "Results this quarter"}]


def test_none_shrank_is_said_and_too_few_gives_no_card():
    up = [r for r in ROWS if (r["revenueYoY"] or 0) > 0]
    c = GR.card(up, IT, "IT companies", QUARTER)
    assert "- None of the 6 IT companies declared so far had lower revenue than a year earlier. [FinLit results page]" in c["text"]
    assert GR.card(ROWS[:1], IT, "IT companies", QUARTER) is None                    # one company is not a group's growth
    locked = [dict(r, revenueYoY=None, revenue=None) for r in ROWS]                    # a plan without the figures: rows come stripped
    assert GR.card(locked, IT, "IT companies", QUARTER) is None


class _Gw:
    def __init__(self, pages):
        self.pages, self.calls = pages, []

    async def json(self, path, params=None, **k):
        self.calls.append((path, dict(params or {})))
        if path == "/api/stocks/search-index":
            return {"rows": []}
        assert path == "/api/results/quarter"
        off = int((params or {}).get("offset", 0))
        rows = self.pages[off // 100] if off // 100 < len(self.pages) else []
        return {"quarter": QUARTER, "locked": False, "rows": rows, "total": sum(len(p) for p in self.pages)}


class _Conn:
    async def fetch(self, sql, *a):
        if "DISTINCT macro_sector" in sql:
            return [{"macro_sector": "Information Technology"}]
        if "company_classification" in sql:
            return [{"symbol": s} for s in sorted(IT)]
        return []


async def test_the_card_reads_the_results_page_for_the_groups_macro_sector():
    gw = _Gw([ROWS])
    c = await GR.group_growth_card(gw, _Conn(), M6_10)
    assert c["kind"] == "group_results" and "Coforge Ltd +31.2%" in c["text"]
    path, params = gw.calls[-1]
    assert path == "/api/results/quarter" and params["sector"] == "Information Technology" and params["sort"] == "revenueYoY"


class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Pool:
    def acquire(self):
        return self

    async def __aenter__(self):
        return _Conn()

    async def __aexit__(self, *a):
        return False


class _Store:
    redis, pool = _Redis(), _Pool()


async def test_card_for_answers_m6_10(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")
    from finlit.ask import companies
    companies._cache.update(at=float("-inf"), names=[], symbols=set())
    c = await cards.card_for(_Store(), _Gw([ROWS]), M6_10, ["paid"])
    companies._cache.update(at=float("-inf"), names=[], symbols=set())
    assert c is not None and c["kind"] == "group_results"


# M6-10 again (the coordinator's before/after pair 2, 24 Dec 2026): the exact prompt still got the IT industry's combined figure ("the 23 largest
# reporters grew revenue 12.8%"), never the ranking. The nightly "ask-cards" job keeps a document card for each most-asked question, and card_for
# served a kept card before any live card; the industry's sums card (ownreports.sums_card, in library_card) was kept for M6-10. A group's revenue
# growth asked for the latest quarter is the live ranking now: a kept card never stands in for it, and the job keeps none for it.
class _KeptRedis(_Redis):
    def __init__(self):
        self.sets = []

    async def get(self, k):
        import json
        return json.dumps({"kind": "section", "text": "In Jul-Sep 2026 the 23 largest reporters grew revenue 12.8%. [IT services report]",
                           "pages": [], "sources": ["search_documents"], "shared": True})

    async def set(self, *a, **k):
        self.sets.append(a)
        return True


class _KeptStore:
    def __init__(self):
        self.redis, self.pool = _KeptRedis(), _Pool()


async def test_a_kept_card_never_stands_in_for_the_live_ranking(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")
    from finlit.ask import companies
    companies._cache.update(at=float("-inf"), names=[], symbols=set())
    store = _KeptStore()
    c = await cards.card_for(store, _Gw([ROWS]), M6_10, ["paid"])
    companies._cache.update(at=float("-inf"), names=[], symbols=set())
    assert c is not None and c["kind"] == "group_results" and "Coforge Ltd +31.2%" in c["text"]
    assert store.redis.sets == []                       # the live ranking is never kept


async def test_another_questions_kept_card_is_still_served(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")
    c = await cards.card_for(_KeptStore(), _Gw([ROWS]), "What drives IT services companies' margins?", ["paid"])
    assert c is not None and c["kind"] == "section" and "12.8%" in c["text"]


async def test_the_nightly_job_keeps_no_card_for_a_groups_growth(monkeypatch):
    async def most(conn, n):
        return [M6_10, "What drives IT services companies' margins?"], {"bank": 2}

    async def lib(conn, fresh=False):
        return None

    async def doc(conn, q, levels):
        return {"kind": "section", "text": "x [y z]", "pages": [], "sources": [], "shared": True}
    monkeypatch.setattr(cards, "most_asked", most)
    monkeypatch.setattr(cards, "library", lib)
    monkeypatch.setattr(cards, "document_card", doc)
    store = _KeptStore()
    res = await cards.precompute(store)
    kept = {a[0] for a in store.redis.sets if str(a[0]).startswith(cards.KEY.split("{")[0])}
    assert kept == {cards.KEY.format(v=cards.VERSION, tier=t, h=cards.qhash("What drives IT services companies' margins?")) for t in ("free", "paid")}
    assert res["questions"] == 2
