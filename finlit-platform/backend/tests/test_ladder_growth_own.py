"""OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's B4): with no model, a growth rate of EPS, revenue or net profit between two
named fiscal years is worked out from FinLit's financials with its working and basis (Q5, S4 got "holds nothing on EPS growth"). The figures are
already on today's share count (task #896, ask/growth.py), so a bonus is never applied again; a like-for-like figure FinLit does not hold is
said so."""
from __future__ import annotations

from finlit.ask import ladder

Q5 = "What is Reliance Industries' 5-year EPS CAGR from FY21 to FY26, adjusted for the October 2024 1:1 bonus issue?"
S4 = "Compute ITC's EPS growth from FY24 to FY26 on a like-for-like basis excluding the hotels business. Show the working."
PROVIDER = "The provider's figure; profit ÷ EPS gives about 1,353 crore shares in every year from FY19 to FY26."


def fin(eps, periods=("FY21", "FY22", "FY23", "FY24", "FY25", "FY26"), reported=None):
    d = {"profitAndLoss": {"periods": list(periods), "rows": {"eps": list(eps), "revenue": [100.0 * (i + 1) for i in range(len(periods))]}},
         "epsBasis": {"provider": PROVIDER}}
    if reported:
        d["epsReported"] = {"years": [{"fiscalYear": y, "adjusted": {"epsBasic": v, "status": "adjusted"}} for y, v in reported.items()]}
    return d


def test_the_growth_a_question_asks():
    assert ladder.growth_ask(Q5) == ("eps", 21, 26) and ladder.growth_ask(S4) == ("eps", 24, 26)
    assert ladder.growth_ask("How did TCS's revenue grow from FY22 to FY26?") == ("revenue", 22, 26)
    for q in ("What is Reliance's EPS?", "What was TCS's revenue in FY26?", "How fast is ITC growing?"):
        assert ladder.growth_ask(q) is None, q


def test_q5_the_working_from_the_companys_reported_eps_and_the_bonus_never_applied_twice():
    lines = ladder.growth_lines("RELIANCE", fin([36.33, 44.87, 49.29, 51.45, 51.47, 55.01], reported={"FY21": 38.20, "FY26": 59.69}), "eps", 21, 26, Q5)
    assert lines[0] == ("- RELIANCE EPS: FY21 ₹38.20, FY26 ₹59.69; compound annual growth (CAGR) of 9.3% a year over 5 years, worked as "
                        "(59.69 ÷ 38.2)^(1/5) − 1 (in all 56.3%) (FinLit's financials, finlitventures.com/stocks/RELIANCE).")
    assert lines[1].startswith("- Basis: the EPS the company printed in its own filings, adjusted for each later bonus and split")
    assert lines[2] == "- The bonus is already in these figures: halving the earlier year's EPS again would count it twice."
    # the provider's row when the company's own figure is not held for both years, with its basis said
    lines = ladder.growth_lines("RELIANCE", fin([36.33, 44.87, 49.29, 51.45, 51.47, 55.01]), "eps", 21, 26, Q5)
    assert "FY21 ₹36.33, FY26 ₹55.01; compound annual growth (CAGR) of 8.7% a year over 5 years" in lines[0]
    assert "already on today's share count" in lines[1] and PROVIDER in lines[1]


def test_s4_says_the_like_for_like_figure_is_not_held_and_a_missing_year_is_never_filled():
    lines = ladder.growth_lines("ITC", fin([16.4, 15.1, 15.5]  , periods=("FY24", "FY25", "FY26")), "eps", 24, 26, S4)
    assert "FY24 ₹16.40, FY26 ₹15.50; compound annual growth (CAGR) of -2.8% a year over 2 years" in lines[0]
    assert lines[-1].startswith("- These are ITC's figures as reported; a like-for-like figure that leaves out one business is not in FinLit's data")
    gap = ladder.growth_lines("ITC", fin([16.4, 15.1], periods=("FY24", "FY25")), "eps", 24, 26, S4)
    assert gap == ["- ITC EPS: FinLit's financials hold no figure for FY26, so the growth rate is not worked out "
                   "(FinLit's financials, finlitventures.com/stocks/ITC)."]


class GW:
    async def json(self, path, params=None, **k):
        return {"pieces": []}

    async def call(self, *a, **k):
        raise RuntimeError("no card here")


async def test_q5_with_no_model_answers_the_growth_first_and_no_longer_says_eps_growth_is_not_held(monkeypatch):
    async def financials(gw, sym):
        return fin([36.33, 44.87, 49.29, 51.45, 51.47, 55.01], reported={"FY21": 38.20, "FY26": 59.69})
    monkeypatch.setattr(ladder, "_financials", financials)
    got = await ladder.no_model(GW(), Q5, named=["RELIANCE"], intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and "compound annual growth (CAGR) of 9.3% a year" in got["text"], got["text"]
    assert "holds nothing on EPS growth" not in got["text"]


async def test_a_growth_read_that_holds_neither_year_is_the_honest_reply_with_that_said_first(monkeypatch):
    """B7's dry run (the coordinator's (D)): an answer whose only line says a read found nothing is the honest reply, never a data answer."""
    async def financials(gw, sym):
        return fin([16.4, 15.1], periods=("FY24", "FY25"))
    monkeypatch.setattr(ladder, "_financials", financials)
    got = await ladder.no_model(GW(), S4, named=["ITC"], intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have", got["text"]
    assert got["text"].startswith("ITC EPS: FinLit's financials hold no figure for FY26, so the growth rate is not worked out")
    assert ladder.HAVE_INTRO in got["text"]
