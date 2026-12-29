"""B91 (mutual fund basics): every worked figure a member reads is recomputed here, so no hand arithmetic reaches a member (the coordinator's
bar, 24 Dec 2026). Fund figures come from tests/fixtures/learn_b91_fund.json (FinLit's /api/mf for the fund's direct and regular growth plans,
read 24 Dec 2026, from AMFI's NAV files); the illustrations are recomputed from their stated assumptions."""
import bisect
import json
import re
from datetime import date
from pathlib import Path

from finlit.learn import pack

FX = json.loads((Path(__file__).parent / "fixtures" / "learn_b91_fund.json").read_text())
D, R = FX["direct"], FX["regular"]


def _inr(x: float, dp: int = 0) -> str:
    whole, _, frac = f"{x:.{dp}f}".partition(".")
    s, w = whole[-3:], whole[:-3]
    while w:
        s, w = w[-2:] + "," + s, w[:-2]
    return "₹" + s + ("." + frac if frac else "")


def _day(x: date) -> str:
    return f"{x.day} {x:%b %Y}"


def _faq(question: str) -> str:
    body = next(s for s in pack.doc("B91")["sections"] if s["key"] == "faq")["body_html"]
    i = body.index(question)
    return re.sub(r"<[^>]+>", " ", body[i:body.index("</details>", i)])


def test_direct_and_regular_five_year_figures():
    a = _faq("What is the difference between direct and regular plans?")
    d5, r5 = D["returns"]["5y"]["value"], R["returns"]["5y"]["value"]
    assert D["returns"]["5y"]["kind"] == R["returns"]["5y"]["kind"] == "cagr" and D["navDate"] == R["navDate"]
    assert f"{d5}% a year" in a and f"{r5}%" in a and _day(date.fromisoformat(D["navDate"])) in a
    assert _inr(100000 * (1 + d5 / 100) ** 5) in a and _inr(100000 * (1 + r5 / 100) ** 5) in a and d5 > r5
    ter_d, ter_r = (float(FX["facts"][k]["value"].split("%")[0]) for k in ("terDirect", "terRegular"))
    assert f"{ter_d:.2f}% a year for the direct plan and {ter_r:.2f}% for the regular plan, {ter_r - ter_d:.2f} points apart" in a


def test_low_nav_units_for_ten_thousand():
    a = _faq("What is NAV, and does a low NAV make a fund cheap?")
    assert _inr(D["nav"], 4) in a and _inr(R["nav"], 4) in a
    assert f"{10000 / D['nav']:.2f}" in a and f"{10000 / R['nav']:.2f}" in a


def test_idcw_illustration():
    a = _faq("What is the difference between growth and IDCW options?")
    assert "₹50,000" in a and "₹48,000" in a and "₹2,000" in a and 1000 * 48 + 1000 * 2 == 1000 * 50 and "assumed" in a


def test_rolling_three_year_windows_from_the_weekly_navs():
    s = FX["direct_series_10y"]
    t = [date.fromisoformat(x) for x in s["t"]]
    o, v = [x.toordinal() for x in t], s["v"]
    got = []
    for i, ti in enumerate(t):
        end = ti.replace(year=ti.year + 3) if not (ti.month == 2 and ti.day == 29) else ti.replace(year=ti.year + 3, day=28)
        j = bisect.bisect_left(o, end.toordinal())
        if j >= len(o):
            break
        if o[j] - end.toordinal() <= 7:
            got.append(((v[j] / v[i]) ** (365.25 / (o[j] - o[i])) - 1, t[i], t[j]))
    got.sort()
    lo, hi, mid = got[0], got[-1], got[len(got) // 2][0]
    a = _faq("What is the difference between point-to-point and rolling returns?")
    assert f"{len(got)} three-year windows" in a and f"{D['returns']['3y']['value']}% a year" in a
    assert f"{lo[0] * 100:.2f}% a year ({_day(lo[1])} to {_day(lo[2])})" in a
    assert f"{hi[0] * 100:.1f}% ({_day(hi[1])} to {_day(hi[2])})" in a and f"middle one {mid * 100:.1f}%" in a
    assert _day(t[0]) in a and _day(max(g[1] for g in got)) in a


def test_sip_and_lump_sum_on_both_assumed_paths():
    a = _faq("SIP or lump sum: which works better when markets are high?")
    for path in ([100 + 2 * k for k in range(13)], [100, 95, 90, 85, 80, 75, 80, 85, 90, 95, 100, 105, 110]):
        assert _inr(120000 / path[0] * path[-1]) in a and _inr(sum(10000 / p for p in path[:12]) * path[-1]) in a
    assert "assumed" in a and "recommends neither" in a


def test_riskometer_levels():
    a = _faq("What does the riskometer mean?")
    assert all(x in a for x in ("Low, Low to Moderate, Moderate, Moderately High, High and Very High", "levels 1 to 6"))
    risk, md = FX["facts"]["riskometer"], D["maxDrawdown"]
    assert risk["value"] == risk["benchmarkRisk"] == "Very High" and f"Very High (level 6) on {_day(date.fromisoformat(risk['asOf']))}" in a
    assert f"fell {abs(md['value'])}% from {_day(date.fromisoformat(md['peak']))} to {_day(date.fromisoformat(md['trough']))}" in a


def test_what_a_mutual_fund_is_cost_and_units():
    a = _faq("What is a mutual fund, and how is it different from buying stocks directly?")
    ter = float(FX["facts"]["terDirect"]["value"].split("%")[0])
    assert f"charged {ter:.2f}% a year on 8 Nov 2026" in a and f"about {_inr(ter / 100 * 100000)} a year on a ₹1,00,000 holding" in a
    assert f"bought {10000 / D['nav']:.2f} units" in a and f"{10000 // 1000} shares of one company" in a
    assert "registered with SEBI" in a and "trust" in a


def test_the_worked_example_is_named_dated_and_labelled_past_returns():
    what = next(s for s in pack.doc("B91")["sections"] if s["key"] == "what")["body_html"]
    assert f"Direct Plan – Growth (AMFI code {D['code']}) and Regular Plan – Growth ({R['code']})" in what
    assert f"with NAVs to {_day(date.fromisoformat(D['navDate']))}" in what and "past returns, not a guide to future ones" in what
    for q in ("What is the difference between direct and regular plans?", "What is the difference between point-to-point and rolling returns?"):
        assert "These are past returns, not a guide to future ones." in _faq(q)
