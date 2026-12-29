"""The member's own mix of companies (C3.1 to C3.3 of the owner's 35; the plan approved on 27 Dec 2026 with the coordinator's five changes):
verdict first, scope second, what the mix leans on and never a judgement of the member, two sides for C3.1, equal amounts said and "Tell me the
amounts" offered, C3.2 not repeating C3.1, FinLit choosing no investments, and the document private (never to the word writer). The companies'
figures are the local live data pack's (27 Dec 2026); the risk lines and the Nifty 500's weights are FinLit Learn's own, as the pack holds them."""
from __future__ import annotations

import pytest

from finlit.ask import answerdoc as D, answermix as M

C31 = "I hold HDFC Bank, Infosys and ITC. What are the main risks in this mix?"
C32 = "What would make it more diversified, in general terms?"
C33 = "Which sectors am I missing?"
HELD = [{"symbol": "HDFCBANK", "name": "HDFC Bank", "sector": "Financial Services", "industry": "Banks", "basic_industry": "Private Sector Bank",
         "market_cap": 1327849.62, "roe": 13.27, "debt_to_equity": None, "report": "2026-12-27"},
        {"symbol": "INFY", "name": "Infosys", "sector": "Information Technology", "industry": "IT - Software",
         "basic_industry": "Computers - Software & Consulting", "market_cap": 439105.53, "roe": 31.03, "debt_to_equity": 0.0, "report": "2026-12-27"},
        {"symbol": "ITC", "name": "ITC", "sector": "Fast Moving Consumer Goods", "industry": "Diversified FMCG", "basic_industry": "Diversified FMCG",
         "market_cap": 370276.78, "roe": 26.44, "debt_to_equity": 0.0, "report": "2026-12-27"}]
GOLD = ("free", "paid")


@pytest.mark.parametrize("q, k", [(C31, "risks"), ("I own TCS and Wipro; how risky is this mix?", "risks"), (C32, "diversify"), (C33, "missing"),
                                  ("My portfolio has HDFC Bank and ICICI Bank. What does it depend on?", "risks"),
                                  ("What are the risks of HDFC Bank?", None), ("Which sector is the largest in the Nifty 500?", None)])
def test_the_three_questions_are_read(q, k):
    assert M.kind(q) == k


def test_a_follow_up_takes_the_companies_named_before():
    assert M.carried(C32, [C31]) == "I hold HDFC Bank, Infosys and ITC. What would make it more diversified, in general terms?"
    assert M.carried(C33, [C32, C31]) == "I hold HDFC Bank, Infosys and ITC. Which sectors am I missing?"
    assert M.carried(C33, ["What is a REIT?"]) == C33                         # no mix named before: as asked
    assert M.carried("What are the risks of HDFC Bank?", [C31]) == "What are the risks of HDFC Bank?"


def _doc(q, levels=GOLD):
    d = M.mix(q if "I hold" in q else M.carried(q, [C31]), HELD, levels)
    assert d is not None and D.validate(d) == [], D.validate(d) if d else None
    return d


@pytest.mark.parametrize("levels", [GOLD, ("free",)])
@pytest.mark.parametrize("q", [C31, C32, C33])
def test_every_document_is_valid_private_and_starts_with_its_verdict_then_scope(q, levels):
    d = _doc(q, levels)
    kinds = [b["kind"] for b in d["blocks"]]
    assert kinds[:2] == ["verdict", "scope"] and d["private"] is True and D.is_private(d)
    assert "read as equal amounts, since none were given" in d["blocks"][1]["text"]
    low = D.to_text(d).lower()
    assert not any(w in low for w in ("well diversified", "poorly diversified", "you should", "we recommend", "buy ", "sell "))


def test_c31_says_what_the_mix_leans_on_with_each_industrys_risk_line():
    d = _doc(C31)
    text = D.to_text(d)
    assert text.splitlines()[0] == (                                    # the coordinator, 27 Dec: line one answers what was asked, the main risks
        "The main risks are each industry's own: deposit costs, unsecured-loan stress and the new loss rules for HDFC Bank; a US slowdown, AI price cuts "
        "and a stronger rupee for Infosys; slower volumes, input costs and more tobacco tax for ITC.")
    sides = next(b for b in d["blocks"] if b["kind"] == "twosides")
    assert sides["left"] == {"title": "What this mix spreads", "points": ["These three companies are in three different sectors."]}
    assert sides["right"]["title"] == "What it leans on" and [D.said(p, d["cells"]) for p in sides["right"]["points"]] == [
        "All three are large companies, each worth ₹3,70,277 crore or more, so a fall in the whole market would touch them all."]
    assert text.count("Deposit costs") + text.count("deposit costs") == 1                       # a fact is said once
    assert [f["text"] for f in d["blocks"][-1]["items"]][0] == "Tell me the amounts"


def test_c31_on_a_plan_that_opens_no_risk_section_keeps_the_side_and_says_why():
    sides = next(b for b in _doc(C31, ("free",))["blocks"] if b["kind"] == "twosides")
    assert sides["right"]["points"] == [] and "no risk line open to your plan" in sides["right"]["emptyWhy"]


def test_c32_does_not_repeat_c31_and_says_finlit_chooses_no_investments():
    d = _doc(C32)
    text = D.to_text(d)
    assert text.startswith("In general terms, a mix is spread more widely when") and "FinLit doesn't choose investments" in d["blocks"][-3]["text"]          # the answer first
    assert "Deposit costs" not in text and "twosides" not in [b["kind"] for b in d["blocks"]]       # C3.1's lines are not said again
    assert "Healthcare (7.4%), Automobile and Auto Components (7.3%) and Oil, Gas & Consumable Fuels (6.8%)" in text


def test_c33_names_the_sectors_held_and_the_largest_not_held_with_their_weights():
    d = _doc(C33)
    first = D.to_text(d).splitlines()[0]
    assert first == ("These companies are in Financial Services, Information Technology and Fast Moving Consumer Goods, which together weigh 44.0% "
                     "of the Nifty 500. The largest sectors they're not in are Healthcare (7.4%), Automobile and Auto Components (7.3%) and Oil, "
                     "Gas & Consumable Fuels (6.8%).")
    table = next(b for b in d["blocks"] if b["kind"] == "table")
    assert len(table["rows"]) == 10 and table["note"] == "The smaller sectors, {rest} together, are not shown."


def test_c33_on_a_plan_without_the_weights_says_so():
    d = _doc(C33, ("free",))
    assert any(b["kind"] == "nothold" and "your plan doesn't open" in b["text"] for b in d["blocks"])


def test_fewer_than_two_companies_read_is_no_document():
    assert M.mix(C31, HELD[:1], GOLD) is None and M.mix("What is a REIT?", HELD, GOLD) is None


async def test_the_answer_document_is_built_from_the_companies_routes():
    from finlit.ask import answersend, companies
    from test_ask import FakeGateway
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})
    rows = [["HDFCBANK", "HDFC Bank Ltd"], ["INFY", "Infosys Ltd"], ["ITC", "ITC Ltd"]]
    routes = {"/api/stocks/search-index": {"rows": rows}}
    for h in HELD:
        routes[f"/api/taxonomy/company/{h['symbol']}"] = {k: h[k] for k in ("sector", "industry", "basic_industry")}
        routes[f"/api/stocks/{h['symbol']}/ratios"] = {"latest": {"market_cap": {"value": h["market_cap"]}, "roe": {"value": h["roe"]},
                                                                  **({"debt_to_equity": {"value": h["debt_to_equity"]}} if h["debt_to_equity"] is not None else {})},
                                                       "meta": {"generatedAt": "2026-12-27T01:25:13+00:00"}}
    d = await answersend.build(FakeGateway(routes), C31, None, None, GOLD)
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})
    assert d is not None and d["private"] is True and D.to_text(d).startswith("The main risks are each industry's own: deposit costs")


# The local run of the 35 (27 Dec 2026): with a company FinLit has not classified, the verdict counted "2 sectors" (a typed figure) and with
# none classified "0 sectors" and two empty sides; C3.3 failed outright. A company with no sector is named as such, never counted as one.
def _unclassified(*syms):
    return [dict(h, sector=None, industry=None, basic_industry=None) if h["symbol"] in syms else dict(h) for h in HELD]


@pytest.mark.parametrize("q", [C31, C32, C33])
@pytest.mark.parametrize("missing", [("ITC",), ("HDFCBANK", "INFY", "ITC")])
def test_a_company_with_no_sector_is_named_never_counted(q, missing):
    d = M.mix(q if "I hold" in q else M.carried(q, [C31]), _unclassified(*missing), GOLD)
    assert d is not None and D.validate(d) == [], D.validate(d) if d else None
    text = D.to_text(d)
    assert "0 sectors" not in text and "2 sectors" not in text
    if q != C32:
        assert "isn't in FinLit's classification" in text or "aren't in FinLit's classification" in text


def test_no_sector_reads_not_held_while_one_company_is_not_classified():
    """The coordinator, 27 Dec: "Fast Moving Consumer Goods: not held" beside an unclassified ITC was a false statement."""
    for q in (C32, C33):
        text = D.to_text(M.mix(M.carried(q, [C31]), _unclassified("ITC"), GOLD))
        assert "not held" not in text and "they're not in" not in text and "none of these companies is in" not in text
    assert "| Fast Moving Consumer Goods | 5.3% | not by HDFC Bank or Infosys |" in text and "FinLit can't say which sectors this mix is missing" in text.splitlines()[0]
    assert "main risks are each industry's own" not in D.to_text(M.mix(C31, _unclassified("ITC"), GOLD))          # the risks of two are not the mix's


def test_a_company_is_named_as_it_writes_itself():
    from finlit.ask.answersend import _name
    assert _name(None, "ETERNAL", "ETERNAL Ltd") == "Eternal" and _name(None, "TATASTEEL", "Tata Steel Ltd") == "Tata Steel"
    assert [_name(None, s, n) for s, n in (("ITC", "ITC Ltd"), ("IRCTC", "IRCTC"), ("MRF", "MRF Ltd"))] == ["ITC", "IRCTC", "MRF"]


# The coordinator's read of C3.3 and C3.1 (27 Dec 2026): "your mix facts must never let a sector read 'not held' while one of the holdings has
# no classification"; with ITC unclassified the run said FMCG was "not held" and that these companies are "not in" the largest other sectors.
# A sector not held by the classified companies is said as such, by name; and FinLit says it can't tell which sectors the mix is missing.
def test_with_a_holding_unclassified_no_sector_reads_not_held():
    d = M.mix(C33, _unclassified("ITC"), GOLD)
    text = D.to_text(d)
    assert "not held" not in text and "they're not in" not in text
    assert text.splitlines()[0] == ("HDFC Bank and Infosys are in Financial Services and Information Technology, which together weigh 38.7% of the "
                                    "Nifty 500. ITC isn't in FinLit's classification yet, so FinLit can't say which sectors this mix is missing.")
    table = next(b for b in d["blocks"] if b["kind"] == "table")
    cells = {r["cells"]["s"]["text"]: r["cells"]["h"]["text"] for r in table["rows"]}
    assert cells["Financial Services"] == "held" and cells["Fast Moving Consumer Goods"] == "not by HDFC Bank or Infosys"
    d2 = M.mix(M.carried(C32, [C31]), _unclassified("ITC"), GOLD)
    t2 = D.to_text(d2)
    assert "none of these companies is in" not in t2
    assert "that neither HDFC Bank nor Infosys is in:" in t2 and "ITC isn't in FinLit's classification yet, so it may be in one of them." in t2
