"""Task #617: the correctness test (ask/factcheck.py): answers scored for being RIGHT, against FinLit's own figures read at the time of the run
('facts') or IndFin-Bench's answers ('indfin', judged by Claude). The rows here are made up in IndFin-Bench's shape (its licence: evaluation only)."""

from types import SimpleNamespace as NS

import pytest

from finlit.ask import factcheck as F


@pytest.mark.parametrize("text,crore", [
    ("revenue of ₹2,55,324 crore", 255324.0), ("₹2.55 lakh crore", 255000.0), ("Rs 9,500 cr", 9500.0), ("₹4,045.8 million", 404.58),
    ("₹1,060.02 Lakhs", 10.6002), ("USD 3 billion", 300.0),
])
def test_amounts_in_indian_units_are_read_in_crore(text, crore):
    assert F.amounts_crore(text)[0] == pytest.approx(crore)


def test_a_figure_matches_within_its_tolerance():
    assert F.matches("amount", 255324, "Revenue was ₹2.55 lakh crore in FY26")                 # 0.1% off: right
    assert not F.matches("amount", 255324, "Revenue was ₹2.3 lakh crore in FY26")               # 10% off: wrong
    assert F.matches("percent", 18.4, "ROE of 18.2% (TTM)") and not F.matches("percent", 18.4, "ROE of 17.2%")
    assert F.matches("multiple", 24.1, "It trades at a P/E of 25.9") and F.matches("multiple", 24.1, "about 23x earnings")
    assert not F.matches("multiple", 24.1, "P/E of 30")


def test_gold_comes_from_finlits_own_figures():
    fin = {"yearly": {"pl": {"periods": ["FY25", "FY26"], "rows": {"revenue": [240000.0, 255324.0], "net_profit": [46000.0, None]}}},
           "quarterly": {"pl": {"periods": ["Q2FY26", "Q3FY26", "Q4FY26", "Q1FY27", "Q2FY27"], "rows": {"revenue": [60000, 61000, 62000, 63000, 66000]}}}}
    rat = {"latest": {"roe": {"value": 18.4}, "pe": {"value": 24.1}, "pb": {"value": "n/a"}}}
    own = {"latest": [{"label": "Promoters", "value": 50.3}, {"label": "FII", "value": 20.0}]}
    rows = {r["id"]: r for r in F.gold_rows("RELIANCE", fin, rat, own)}
    assert rows["RELIANCE-revenue-fy"]["gold"] == 255324.0 and "FY26" in rows["RELIANCE-revenue-fy"]["question"]
    assert rows["RELIANCE-net_profit-fy"]["gold"] == 46000.0 and "FY25" in rows["RELIANCE-net_profit-fy"]["question"]   # the newest year with a figure
    assert rows["RELIANCE-revenue-yoy"]["gold"] == pytest.approx(10.0)                        # Q2FY27 66,000 against Q2FY26 60,000
    assert rows["RELIANCE-roe"]["kind"] == "percent" and rows["RELIANCE-pe"]["kind"] == "multiple" and rows["RELIANCE-promoter"]["gold"] == 50.3
    assert F.gold_rows("X", {}, {}, {}) == []                                                  # no figure, no question


def test_indfin_rows_in_its_shape():
    raw = [{"Question_Num": "7", "Question": "What did Example Ltd report as CWIP in FY24? (Only refer official filings)", "Complexity_Category":
            "Single-Company-Single-Fact", "Atomic_Fact": "₹1,150.23 Crores"}, {"Question_Num": "8", "Question": "", "Atomic_Fact": "x"}]
    rows = F.indfin_rows(raw)
    assert rows == [{"id": "indfin-7", "question": raw[0]["Question"], "kind": "judge", "gold": None, "goldText": "₹1,150.23 Crores",
                     "tier": "Single-Company-Single-Fact"}]


class Judge:
    def __init__(self, reply):
        self.reply, self.asked = reply, []
        self.messages = self

    async def create(self, **kw):
        self.asked.append(kw)
        return NS(content=[NS(text=self.reply)])


async def test_scoring_right_wrong_missing_and_judged():
    live = {"id": "a", "question": "q", "kind": "percent", "gold": 18.4, "goldText": "18.40%"}
    assert (await F.score(live, "ROE was 18.3%", None))["verdict"] == "correct"
    assert (await F.score(live, "ROE was 12%", None))["score"] == 0.0
    assert (await F.score(live, "", "HTTP 500"))["verdict"] == "missing"
    j = Judge('{"verdict": "partial", "why": "one of two years right"}')
    row = {"id": "indfin-1", "question": "q", "kind": "judge", "gold": None, "goldText": "₹43.41 Cr and ₹52.13 Cr"}
    got = await F.score(row, "₹43.41 crore in FY23", None, j)
    assert (got["verdict"], got["score"]) == ("partial", 50.0) and "Right answer: ₹43.41 Cr and ₹52.13 Cr" in j.asked[0]["messages"][0]["content"]
    assert (await F.score(row, "x", None, Judge("not json")))["verdict"] == "unjudged"
    # FinLit AI plan F3 (NO-API.md row 14, task #832): with no judge model the right answer's figures are looked for by code (it was "unjudged")
    assert (await F.score(row, "x", None, None))["verdict"] == "wrong"
    assert (await F.score(row, "₹43.41 crore in FY23", None, None))["verdict"] == "partial"
    assert (await F.score(row, "₹43.41 Cr in FY23 and ₹52.13 Cr in FY24", None, None))["verdict"] == "correct"
    assert (await F.score({**row, "goldText": "Yes, the company is debt free"}, "x", None, None))["verdict"] == "unjudged"


def test_the_summary_by_kind():
    res = [{"verdict": "correct", "score": 100.0, "kind": "amount"}, {"verdict": "wrong", "score": 0.0, "kind": "amount"},
           {"verdict": "partial", "score": 50.0, "kind": "percent"}]
    s = F.summary(res)
    assert s["overall"] == {"n": 3, "correctPct": 33.3, "partialPct": 33.3, "score": 50.0}
    assert s["byKind"]["amount"]["correctPct"] == 50.0


def test_the_check_accepts_the_two_new_sets():
    from finlit.ask import check
    assert check.StartIn(style="v1", qset="facts").qset == "facts" and check.StartIn(style="v1", qset="indfin").qset == "indfin"
    assert set(check.FACT_SETS) == {"facts", "indfin"}
