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


# ------------------------------------------------------------------------------------------------ TRD-04, 28 Dec 2026: every plan gets a document
def test_the_last_five_sessions_are_told():
    text = D.to_text(of())
    assert "Five trading days earlier, on " in text and any(w in text for w in ("risen since", "fallen since", "hardly moved since"))
    assert "so " not in first(of()).lower()          # the band is named, nothing is drawn from it


def free():
    prices = copy.deepcopy(PRICES)
    prices["technical"] = {k: prices["technical"][k] for k in ("price", "ema50", "vsEma200Pct")}
    return prices


def test_a_plan_without_it_is_told_what_it_is_and_which_plan_holds_it():
    doc = R.shut("RELIANCE", "Reliance Industries", free())
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "27.8" not in text and "overbought" in first(doc) and "50-day average" in text and "200-day average" in text
    assert [b["text"] for b in doc["blocks"] if b["kind"] == "plan"] == ["Reliance Industries' RSI, today and over the past months, is part of the Gold and Platinum plans."]
    assert R.shut("RELIANCE", "Reliance Industries", PRICES) is None and R.shut("RELIANCE", "x", None) is None          # held, or not read: another matter


@pytest.mark.parametrize("tier,showcase,held", [("free", (), False), ("silver", (), False), ("gold", (), True), ("all", (), True), ("free", ("RELIANCE",), True)])
@pytest.mark.parametrize("q,page", [(ASK, None), ("What is the RSI of this stock, and is it overbought?", "reliance")])
async def test_each_plan_s_document(monkeypatch, tier, showcase, held, q, page):
    class Gw:
        async def json(self, path, params=None, **k):
            return (PRICES if held else free()) if path.endswith("/price-1Y") else {"profile": {"name": "Reliance Industries Ltd"}}

    async def named(gw, q, limit=2):
        return ["RELIANCE"] if "Reliance" in q else []

    async def load(gw):
        return [], {"RELIANCE"}
    monkeypatch.setattr(answersend.companies, "named_in", named)
    monkeypatch.setattr(answersend.companies, "load", load)
    doc = await answersend.build(Gw(), q, page, tier=tier, showcase=showcase)
    assert D.validate(doc) == [] and ("27.8" in D.to_text(doc)) is held and any(b["kind"] == "plan" for b in doc["blocks"]) is not held
