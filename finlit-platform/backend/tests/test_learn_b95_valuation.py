"""B95 (valuation methods): every worked figure a member reads is recomputed here from Hindustan Unilever's FinLit figures
(tests/fixtures/learn_b95_hul.json: FinLit's /api/stocks/HINDUNILVR, its financials and quote, read 24 Dec 2026) and the stated assumptions,
so no hand arithmetic reaches a member (the coordinator's bar). The doc states no fair value, target or value per share for the company."""
import html
import json
import re
from pathlib import Path

from finlit.learn import pack

FX = json.loads((Path(__file__).parent / "fixtures" / "learn_b95_hul.json").read_text())
P, N = FX["price"], FX["sharesCr"]
Y, B26, CF = FX["pl"]["FY26"], FX["bs"]["FY26"], FX["cf"]
YRS = ("FY22", "FY23", "FY24", "FY25", "FY26")


def _inr(x: float, dp: int = 0) -> str:
    whole, _, frac = f"{x:.{dp}f}".partition(".")
    s, w = whole[-3:], whole[:-3]
    while w:
        s, w = w[-2:] + "," + s, w[:-2]
    return "₹" + s + ("." + frac if frac else "")


def _faq(question: str) -> str:
    body = html.unescape(next(s for s in pack.doc("B95")["sections"] if s["key"] == "faq")["body_html"])
    i = body.index(question)
    return " ".join(re.sub(r"<[^>]+>", " ", body[i:body.index("</details>", i)]).split())


def _ev():
    return P * N + B26["borrowings"] - B26["cash"]


def _implied(r, f0=None, gt=0.05, years=10):
    f0 = f0 or CF["FY26"]["free_cash_flow"]

    def value(g):
        pv, f = 0.0, f0
        for t in range(1, years + 1):
            f *= 1 + g
            pv += f / (1 + r) ** t
        return pv + f * (1 + gt) / (r - gt) / (1 + r) ** years
    lo, hi = -0.5, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if value(mid) < _ev() else (lo, mid)
    assert abs(value(mid) - _ev()) < 1
    return mid


def test_the_four_ratios():
    a = _faq("How are P/E, P/B, EV/EBITDA and PEG calculated, and when is each useful?")
    eps = Y["net_profit_continuing"] / N
    bvps = B26["total_equity"] / N
    pe, pb, eve = P / eps, P / bvps, _ev() / Y["operating_profit"]
    g5 = (eps / (FX["pl"]["FY21"]["net_profit_continuing"] / N)) ** 0.2 - 1
    for s in (f"earnings of {_inr(eps, 2)} a share give a P/E of {pe:.1f}", f"book value of {_inr(bvps, 2)} a share gives a P/B of {pb:.2f}",
              f"an enterprise value of {_inr(_ev())} crore", f"gives {eve:.1f}", f"grew {g5 * 100:.2f}% a year from FY21 to FY26, so the PEG is {pe / (g5 * 100):.1f}",
              f"held {_inr(Y['discontinued_profit'])} crore from a discontinued business, left out"):
        assert s in a, s
    # FinLit's own stock page, on the last four quarters, reads within a few per cent of the FY26 figure
    assert abs(FX["finlitKeyMetrics"]["pe"]["value"] - pe) / pe < 0.05


def test_dcf_steps_and_the_one_year_illustration():
    a = _faq("How does a discounted cash flow model work, step by step?")
    f0 = CF["FY26"]["operating"] + CF["FY26"]["capex"]
    assert f0 == CF["FY26"]["free_cash_flow"]
    ke = FX["gsec10"]["value"] + 0.6 * 6
    f1 = f0 * 1.08
    assert f"{_inr(CF['FY26']['operating'])} − {_inr(-CF['FY26']['capex'])} = {_inr(f0)} crore in FY26" in a
    assert f"is {_inr(f1)} crore, worth {_inr(f1 / (1 + ke / 100))} crore today at an assumed {ke:.2f}%" in a
    assert all(f"Step {n}:" in a for n in range(1, 6)) and "states no value per share" in a


def test_capm_and_wacc():
    a = _faq("What is WACC, and how do you estimate the cost of equity with CAPM?")
    ke = FX["gsec10"]["value"] + 0.6 * 6
    wacc = 0.8 * ke + 0.2 * 9 * (1 - 0.2517)
    assert f"= {FX['gsec10']['value']:.2f}% + 0.6 × 6% = {ke:.2f}%" in a and f"= {wacc:.2f}%" in a and "(FBIL, 4 Dec 2026)" in a
    assert B26["borrowings"] == 0 and "had no borrowings on 31 Mar 2026" in a


def test_free_cash_flow_against_profit():
    a = _faq("Why is free cash flow more important than accounting profit for valuation?")
    fcf = sum(CF[p]["free_cash_flow"] for p in YRS)
    prof = sum(FX["pl"][p]["net_profit_continuing"] for p in YRS)
    div = sum(-CF[p]["dividends_paid"] for p in YRS)
    assert f"added up to {_inr(fcf)} crore and its profit to {_inr(prof)} crore, a cash conversion of {fcf / prof * 100:.0f}%" in a
    assert f"it paid {_inr(div)} crore in dividends" in a
    assert f"{_inr(CF['FY24']['free_cash_flow'])} crore in FY24 against profit from continuing operations of {_inr(FX['pl']['FY24']['net_profit_continuing'])} crore" in a


def test_reverse_dcf_solves_for_the_implied_growth():
    a = _faq("What growth is built into the current share price (a reverse DCF)?")
    ke = (FX["gsec10"]["value"] + 0.6 * 6) / 100
    g, g10, g12 = _implied(ke), _implied(0.10), _implied(0.12)
    assert f"shares were worth {_inr(P * N)} crore and its enterprise value {_inr(_ev())} crore" in a
    assert f"implies free cash flow growth of about {g * 100:.1f}% a year for 10 years" in a
    assert f"At a 10% discount rate the implied growth is {g10 * 100:.1f}%, at 12% it is {g12 * 100:.1f}%" in a
    fg = (CF["FY26"]["free_cash_flow"] / CF["FY22"]["free_cash_flow"]) ** 0.25 - 1
    assert f"grew {fg * 100:.1f}% a year from FY22 to FY26" in a and "not a forecast" in a


def test_no_fair_value_or_target_is_stated():
    text = html.unescape(re.sub(r"<[^>]+>", " ", json.dumps(pack.doc("B95"), ensure_ascii=False))).lower()
    for word in ("fair value of", "target price", "intrinsic value of", "a share is worth", "undervalued", "overvalued", "a value per share of"):
        assert word not in text, word
