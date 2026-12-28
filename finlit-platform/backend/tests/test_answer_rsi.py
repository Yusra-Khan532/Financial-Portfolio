"""One company's RSI (ask/answerrsi.py), on the site's own demo prices of Reliance as saved on 29 Sep 2026."""
import copy

import pytest
from test_answer_fill import block
from test_answer_move import PRICES

from finlit.ask import answerdoc as D
from finlit.ask import answerrsi as R
from finlit.ask import answersend

ASK = "What is the RSI of Reliance, and is it overbought?"


def of(**tech):
    prices = copy.deepcopy(PRICES)
    prices["technical"].update(tech)
    return R.rsi_of("RELIANCE", "Reliance Industries", prices)


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


def test_the_report_s_own_figure_and_its_band_stand_in_line_one():
    doc = of()
    assert D.validate(doc) == [] and first(doc) == "Reliance Industries' RSI was 27.8 on 29 Sep 2026, below 30, which is usually called oversold. It describes how fast the price moved, not where it goes next."
    assert "not yet the final close" in block(doc, "scope")["text"] and block(doc, "chart")["series"][0]["values"][-1] == 27.8
    text = D.to_text(doc)
    assert "7.3% below its 50-day average and 11.5% below its 200-day average" in text or "7.3% below its 50-day average and 11.4% below its 200-day average" in text
    for word in ("buy", "sell", "bounce", "expect", "will rise", "will fall"):
        assert word not in text.lower(), word


@pytest.mark.parametrize("v,says", [(72.4, "above 70, which is usually called overbought"), (55.0, "neither overbought nor oversold"), (70.0, "between 30 and 70"), (30.0, "between 30 and 70")])
def test_the_bands_are_the_site_s(v, says):
    doc = of(rsi14=v)
    assert D.validate(doc) == [] and says in first(doc) and block(doc, "chart") is None          # a line that ends elsewhere is not drawn


def test_a_plan_without_it_gets_no_figure_worked_out_around_that():
    prices = copy.deepcopy(PRICES)
    prices["technical"] = {k: prices["technical"][k] for k in ("price", "ema50", "vsEma200Pct")}          # entitlements.KEEP_TECHNICAL
    assert R.rsi_of("RELIANCE", "Reliance Industries", prices) is None and R.rsi_of("RELIANCE", "x", None) is None


def test_which_questions_it_takes():
    assert R.asked(ASK) and R.asked("reliance rsi")
    assert not R.asked("Backtest an RSI strategy on Reliance") and not R.asked("Is Reliance overbought on MACD and RSI?") and not R.asked("What is Reliance's return on equity?")


async def test_it_is_sent_for_a_named_company(monkeypatch):
    class Gw:
        async def json(self, path, params=None, **k):
            return PRICES if path.endswith("/price-1Y") else {"profile": {"name": "Reliance Industries Ltd"}}

    async def named(gw, q, limit=2):
        return ["RELIANCE"]
    monkeypatch.setattr(answersend.companies, "named_in", named)
    doc = await answersend.build(Gw(), ASK, tier="all")
    assert doc["type"] == "measure" and first(doc).startswith("Reliance Industries' RSI was 27.8")
