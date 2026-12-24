"""B96 (diversification, correlation and ETF mechanics): every worked figure a member reads is recomputed here from FinLit's own prices
(tests/fixtures/learn_b96_prices.json: weekly closes of 24 large NSE companies from /api/stocks/<symbol>/price?range=MAX and the 369 ETFs of
/api/etf, read 24 Dec 2026), so no hand arithmetic reaches a member (the coordinator's bar). Describes, never advises."""
import html
import itertools
import json
import random
import re
import statistics as st
from pathlib import Path

from finlit.learn import pack

FX = json.loads((Path(__file__).parent / "fixtures" / "learn_b96_prices.json").read_text())
D, C = FX["dates"], FX["closes"]
SYMS = sorted(C)
RD = D[1:]
RET = {n: [C[n][i] / C[n][i - 1] - 1 for i in range(1, len(D))] for n in SYMS}


def _faq(question: str) -> str:
    body = html.unescape(next(s for s in pack.doc("B96")["sections"] if s["key"] == "faq")["body_html"])
    i = body.index(question)
    return " ".join(re.sub(r"<[^>]+>", " ", body[i:body.index("</details>", i)]).split())


def _basket(names):
    return [sum(RET[n][i] for n in names) / len(names) for i in range(len(RD))]


def _vol(xs):
    return st.pstdev(xs) * 52 ** 0.5


def _corr(a, b):
    ma, mb = st.fmean(a), st.fmean(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5


def _avgcorr(lo, hi):
    idx = [i for i, t in enumerate(RD) if lo <= t <= hi]
    return len(idx), st.fmean(_corr([RET[a][i] for i in idx], [RET[b][i] for i in idx]) for a, b in itertools.combinations(SYMS, 2))


def _grow(rs):
    v = 1.0
    for r in rs:
        v *= 1 + r
    return v


def test_the_prices_are_adjusted_for_splits_and_bonuses():
    # Tata Steel's 1:10 split (2022), Nestlé India's 1:10 split (2024) and Reliance's 1:1 bonus (2024) leave no jump; SBI's +39% week to
    # 5 Feb 2021 is its results week, a real move
    jumps = [(n, RD[i]) for n in SYMS for i, r in enumerate(RET[n]) if abs(r) > 0.35]
    assert jumps == [("SBIN", "2021-02-05")]


def test_how_many_stocks():
    a = _faq("How many stocks do I need for diversification?")
    random.seed(1)
    v = {}
    for k in (1, 2, 5, 10, 20, 24):
        combos = list(itertools.combinations(SYMS, k)) if k in (1, 24) else [random.sample(SYMS, k) for _ in range(400)]
        v[k] = st.fmean(_vol(_basket(c)) for c in combos)
    assert f"one stock alone moved {v[1] * 100:.1f}% a year on average" in a
    assert f"basket of 2 moved {v[2] * 100:.1f}%, 5 moved {v[5] * 100:.1f}%, 10 moved {v[10] * 100:.1f}%, 20 moved {v[20] * 100:.1f}%, and all 24 moved {v[24] * 100:.1f}%" in a
    assert v[1] > v[2] > v[5] > v[10] > v[20] > v[24] and (v[1] - v[10]) > 5 * (v[10] - v[24])      # "most of the reduction came with the first ten"
    assert f"correlation over the period was {_avgcorr(RD[0], RD[-1])[1]:.2f}" in a


def test_correlations_in_the_crash():
    a = _faq("Why do correlations rise in a crisis?")
    n, crash = _avgcorr("2020-02-14", "2020-05-29")
    calm = {y: _avgcorr(f"{y}-01-01", f"{y}-12-31")[1] for y in ("2023", "2024", "2025")}
    assert f"was {crash:.2f} over the {n} weeks from 14 Feb to 29 May 2020, against {calm['2023']:.2f} in 2023, {calm['2024']:.2f} in 2024 and {calm['2025']:.2f} in 2025" in a
    assert crash > max(calm.values()) + 0.2


def test_one_stock_at_thirty_per_cent():
    a = _faq("Am I over-concentrated if one stock is 30% of my portfolio?")

    def cov(x, y):
        mx, my = st.fmean(x), st.fmean(y)
        return sum((p - mx) * (q - my) for p, q in zip(x, y)) / len(x)
    shares = []
    for n in SYMS:
        rest = _basket([m for m in SYMS if m != n])
        p = [0.3 * RET[n][i] + 0.7 * rest[i] for i in range(len(RD))]
        shares.append(0.3 * cov(RET[n], p) / cov(p, p))
    assert f"on average, {st.fmean(shares) * 100:.1f}% of its weekly swings from that one stock ({min(shares) * 100:.1f}% to {max(shares) * 100:.1f}%" in a
    fall = {n: C[n][D.index("2020-03-27")] / max(C[n][i] for i, t in enumerate(D) if t <= "2020-02-21") - 1 for n in SYMS}
    worst = min(fall, key=fall.get)
    assert worst == "AXISBANK" and f"Axis Bank fell {-fall[worst] * 100:.1f}%, so a 30% holding of it alone took {-fall[worst] * 30:.1f} percentage points" in a
    assert f"the 24 stocks fell {-st.fmean(fall.values()) * 100:.1f}% on average" in a and "SEBI-registered investment adviser" in a


def test_etf_price_against_nav():
    a = _faq("How does an ETF keep its price close to its NAV (creation and redemption)?")
    dom = [r["premium"] for r in FX["etfs"] if r["premium"] is not None and r["category"] != "intl" and r["navDate"] == r["priceDate"] == "2026-12-23"]
    med = st.median(dom)
    assert f"of the {len(dom)} ETFs with Indian holdings" in a and f"the median gap was −{abs(med):.2f}%" in a and med < 0
    assert f"{sum(abs(x) <= 0.5 for x in dom)} were within ±0.5% and {sum(abs(x) <= 1 for x in dom)} within ±1%" in a
    nb = next(r for r in FX["etfs"] if r["symbol"] == "NIFTYBEES")
    assert round((nb["price"] / nb["nav"] - 1) * 100, 2) == nb["premium"]             # FinLit's premium is price over NAV, recomputed
    intl = [r for r in FX["etfs"] if r["category"] == "intl"]
    assert f"for {sum(r['navDate'] < r['priceDate'] for r in intl)} of FinLit's {len(intl)} international ETFs" in a
    assert "regulation 2(p)" in a and "regulation 29(3)" in a and "authorised participants" in a


def test_leveraged_and_inverse_drift():
    a = _faq("What are leveraged and inverse ETFs, and why do they lose value over time?")
    assert round(1.1 * 0.9, 2) == 0.99 and round(1.2 * 0.8, 2) == 0.96 and "1.2 × 0.8 = 0.96" in a and "0.9 × 1.1 = 0.99" in a
    b = _basket(SYMS)
    i0 = RD.index("2021-12-03")
    w = b[i0:i0 + 26]
    assert RD[i0 + 25] == "2022-05-27"
    wb, w2, wi = _grow(w) - 1, _grow([2 * r for r in w]) - 1, _grow([-r for r in w]) - 1
    assert wb < 0 and w2 < 2 * wb and wi < 0                                            # both lose more than the multiple says
    assert f"ended the 26 weeks to 27 May 2022 {-wb * 100:.2f}% lower; reset each week, 2× of it ended {-w2 * 100:.2f}% lower and −1× ended {-wi * 100:.2f}% lower" in a
    assert not [r for r in FX["etfs"] if re.search(r"2x|inverse|leverag|bear", r["symbol"], re.I)]
    assert f"list of {len(FX['etfs'])} ETFs" in a and "losses can be larger than the index's fall" in a
