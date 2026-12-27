"""One industry's companies in order (ask/answerrank.py), from the results page's rows. The companies and figures are made up."""
import pytest
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answerrank as R

FIVE = "Which are the five largest private banks by market value, and how did their latest results compare?"


def row(sym, name, cap, np, yoy, **more):
    return {"symbol": sym, "name": f"{name} Limited", "marketCap": cap, "netProfit": np, "profitYoY": yoy, "periodEnd": "2026-09-30", **more}


BANKS = [row("CBANK", "Cedar Bank", 400000, 8000.0, 40.0), row("ABANK", "Ash Bank", 1500000, 21000.0, 5.0), row("BBANK", "Birch Bank", 1000000, 16000.0, 20.0),
         row("DBANK", "Deodar Bank", 390000, 6000.0, 25.0), row("EBANK", "Elm Bank", 60000, None, None), row("FBANK", "Fir Bank", 20000, 200.0, 300.0)]


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


@pytest.mark.parametrize("q, n, by", [(FIVE, 5, "marketCap"), ("Which IT companies grew revenue fastest in the latest quarter?", 5, "revenueYoY"), ("Compare the results of the top 3 cement companies", 3, "marketCap"),
                                      ("Which pharma companies have the highest operating margin?", 5, "opm")])
def test_the_lists_it_makes(q, n, by):
    ask = R.asked(q)
    assert (ask["n"], ask["by"]) == (n, by)


@pytest.mark.parametrize("q", ["Rank private banks by gross NPA", "Top 5 cement companies by market share", "Best private banks to buy", "Which private banks have the highest operating margin?", "Tell me about private banks",
                               "Which IT companies will grow profit fastest?", "Compare HDFC Bank and ICICI Bank"])
def test_the_lists_it_leaves_alone(q):
    assert R.asked(q) is None


def test_by_market_value_and_nothing_is_claimed_over_a_blank():
    doc = R.rank(R.asked(FIVE), BANKS, "2026-09-30")
    text = D.to_text(doc)
    assert D.validate(doc) == [] and first(doc) == ("Of the five largest private sector banks by market value, four have their Sep 2026 quarter in FinLit. "
                                                    "Ash Bank earned the most, \u20b921,000 crore; Cedar Bank's profit grew the fastest, by 40.0% to \u20b98,000 crore.")
    assert [r["cells"]["name"]["text"] for r in block(doc, "table")["rows"]] == ["Ash Bank", "Birch Bank", "Cedar Bank", "Deodar Bank", "Elm Bank"]
    assert "FinLit hasn't read Elm Bank's figures" in text and "Fir Bank" not in text and doc["links"]["Cedar Bank"] == "/stocks/CBANK"
    assert block(doc, "chart")["x"] == ["Ash Bank", "Birch Bank", "Cedar Bank", "Deodar Bank"]


def test_by_growth_among_the_largest_and_a_loss_has_no_change():
    rows = [row(f"C{i}", f"Company {chr(65 + i)}", 1000 - i, 50.0 + i, 5.0 + i, revenueYoY=3.0 + i, opm=12.0) for i in range(25)]
    doc = R.rank(R.asked("Which IT companies grew profit fastest in the latest quarter?"), rows, "2026-09-30")
    assert D.validate(doc) == [] and first(doc).startswith("Among the twenty largest IT companies, Company T grew net profit the most, by 24.0%")
    few = R.rank(R.asked("Which IT companies grew profit fastest in the latest quarter?"), rows[:6], "2026-09-30")
    assert D.validate(few) == [] and first(few).startswith("Among the IT companies in FinLit, Company F")
    down = [row("AA", "Alpha", 900, -40.0, None, revenueYoY=1.0, opm=2.0), row("BB", "Beta", 800, 30.0, -12.0, revenueYoY=2.0, opm=9.0), row("CC", "Gamma", 700, 20.0, -4.0, revenueYoY=-3.0, opm=8.0)]
    doc = R.rank(R.asked("Compare the results of the three largest IT companies"), down, "2026-09-30")
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "Alpha made a net loss." in text and "loss of \u20b940 crore" in text and "Net profit fell at Beta and Gamma." in text


def test_too_few_results_or_another_quarter_give_no_document():
    ask = R.asked(FIVE)
    assert R.rank(ask, BANKS[:1], "2026-09-30") is None and R.rank(ask, BANKS, "2026-12-31") is None


class Conn:
    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def fetch(self, sql, name):
        return [{"symbol": r["symbol"], "macro_sector": "Financial Services"} for r in BANKS] if name == "Private Sector Bank" else []


class Pool:
    def acquire(self):
        return Conn()


class Page:
    def __init__(self, locked=False):
        self.locked = locked

    async def json(self, path, params=None, **k):
        if path == "/api/results/quarter":
            return {"locked": self.locked, "rows": sorted(BANKS + [row("LICI", "Life Insurance Corporation", 600000, 1.0, 1.0)], key=lambda r: -r["marketCap"])}
        return {"rows": []} if path.endswith("search-index") else None


async def test_the_one_door_reads_the_group_and_a_plan_without_the_results_gets_none():
    from finlit.ask import answersend as S
    S.companies._cache.update(at=0.0, names=[], symbols=set())
    doc = await S.build(Page(), FIVE, pool=Pool())
    assert doc["type"] == "ranking" and "Life Insurance" not in D.to_text(doc)
    assert await S.build(Page(locked=True), FIVE, pool=Pool()) is None and await S.build(Page(), FIVE) is None
