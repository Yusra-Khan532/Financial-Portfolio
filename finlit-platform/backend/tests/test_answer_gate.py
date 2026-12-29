"""What a member's plan leaves out of an answer (ask/answergate.py). The page's own gate (auth/entitlements.redact_section, learn/access) has trimmed
the reads before an answer sees them; the answer says so in one line that names the plan, and never that FinLit holds nothing. Each type of answer
is asked by a Free, a Gold and a Platinum member. The past P/Es and the parts paid out are made up, so that they can be told apart."""
import copy
import json
from pathlib import Path

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answergate as G
from finlit.ask import answersend as S
from finlit.auth.entitlements import part_of, redact_section, tier_of
from finlit.learn.access import DOC_PLAN
from finlit.learn.search import access_levels

HELD = json.loads((Path(__file__).parent / "fixtures" / "answer_doc" / "about.json").read_text())
LISTED = {"TITAN": "Titan Company Limited", "DIXON": "Dixon Technologies (India) Limited"}
YEARS = ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"]
SECRET = [61.37, 62.37, 63.37, 64.37, 65.37, 66.37]          # Gold's own figures: past P/Es, shown as 61.4 and so on


def ratios():
    keys = {"valuation": ["pe"], "returns": ["roce", "roe"], "shareholder": ["dividend_payout", "dividend_yield"]}
    latest = {"pe": {"value": 60.4, "period": "TTM"}, "roe": {"value": 33.0, "period": "FY26"}, "roce": {"value": 38.4, "period": "FY26"}}
    return {"latest": latest, "groups": [{"id": g, "keys": list(k)} for g, k in keys.items()], "meta": {"statement": "consolidated"},
            "history": {"periods": YEARS, "rows": {"roe": [13.0, 23.3, 27.4, 37.2, 28.7, 33.0], "roce": [17.6, 24.0, 27.0, 25.1, 27.2, 38.4], "dividend_payout": [31.9, 31.9, 31.9, 31.9, 31.9, 31.9]}},
            "valuationHistory": {"periods": YEARS, "rows": {"pe": SECRET}}}


class Site:
    """The website's routes for one member: the ratios trimmed by the site's own gate."""

    def __init__(self, plan, showcase=()):
        self.tier, self.showcase = tier_of(plan), showcase

    async def json(self, path, params=None, **k):
        if path.startswith(("/api/mf", "/api/etf/")):        # the fund and ETF pages, open to every plan: the fund tests' own routes
            from test_answer_fund import GW as Funds
            return await Funds().json(path, params, **k)
        if path.endswith("search-index"):
            return {"rows": [[s, n, None, True] for s, n in LISTED.items()]}
        sym, part = (path.split("/") + ["", ""])[3:5]
        if path.startswith("/api/taxonomy/company/"):
            return {"industry": "Consumer Durables"}
        if sym not in LISTED or not path.startswith("/api/stocks/"):
            return None
        if part == "ratios":
            whole = ratios()
            return whole if sym in self.showcase else redact_section("ratios", whole, self.tier)
        if part == "peers":
            made = {s: {"pe": pe, "roe": 20.0, "sales_cagr": 10.0, "as_of": "2026-12-26"} for s, pe in ((sym, 60.4), ("AAA", 30.0), ("BBB", 40.0), ("CCC", 50.0))}
            return {"figures": made}
        if part == "events":
            return {"dividendsByFY": {"periods": YEARS, "dps": [4.0, 7.5, 10.0, 11.0, 11.5, 15.0], "partial": []}}
        held = HELD[sym]
        return {"": {"profile": {"name": LISTED[sym]}}, "financials": held["fin"], "ownership": held.get("ownership")}.get(part)


async def asked(q, plan, monkeypatch, showcase=()):
    monkeypatch.setattr(S.companies, "_cache", {"at": 0.0, "names": [], "symbols": set(), "codes": {}})

    async def names(gw, syms):
        return {s: ("", {"AAA": "Alpha Jewels", "BBB": "Beta Jewels", "CCC": "Gamma Jewels"}.get(s) or LISTED.get(s, s)) for s in syms}
    monkeypatch.setattr(S.companies, "names_of", names)
    doc = await S.build(Site(plan, showcase), q, levels=access_levels(DOC_PLAN[plan]), tier=tier_of(plan), showcase=showcase)
    assert doc is not None and D.validate(doc) == [], (q, plan, doc and D.validate(doc))
    return doc


def plan_lines(doc):
    return [b["text"] for b in doc["blocks"] if b["kind"] == "plan"]


ASKED = {"valuation": "Is Titan expensive compared with its own history and its peers?", "advice": "Should I buy Titan now?", "overview": "Tell me about Titan.",
         "change": "How has Titan's business changed over the last few years?", "results": "How were Titan's latest results?", "comparison": "Compare Titan and Dixon Technologies.",
         "measure": "How has Titan's operating margin moved?", "held": "What is Titan's ROCE trend over 10 years?", "dividends": "What is Titan's dividend history?",
         "sector": "Explain the defence sector", "topic": "What is happening with crude oil prices, and which Indian sectors does it affect?"}


@pytest.mark.parametrize("kind", list(ASKED))
async def test_each_type_for_free_gold_and_platinum(kind, monkeypatch):
    free, gold, plat = [await asked(ASKED[kind], p, monkeypatch) for p in ("free", "gold", "platinum")]
    assert gold == plat and plan_lines(gold) == []                      # nothing an answer uses is Platinum's alone
    text = D.to_text(free)
    lines = plan_lines(free)
    assert len(lines) <= 1 and all(t.endswith(f"part of {part_of('gold')}.") for t in lines)
    assert "own P/E of past years" not in text and not any(D.show(v, "x") in text or str(v) in text for v in SECRET)
    if D.to_text(gold) != text.replace("\n\n" + lines[0] if lines else "\0", ""):          # Gold gets more: Free is told so, once
        assert lines, kind
    if kind in ("valuation", "advice"):
        assert "Titan Company's P/E at its past year ends" in lines[0]
    if kind == "valuation":
        assert "61.4 times" in D.to_text(gold) and "66.4 times" in D.to_text(gold)


async def test_the_showcase_company_is_open_to_everyone(monkeypatch):
    doc = await asked(ASKED["valuation"], "free", monkeypatch, showcase=("TITAN",))
    assert "61.4 times" in D.to_text(doc) and not any("past year ends" in t for t in plan_lines(doc))


@pytest.mark.parametrize("plan", ["mfetf", "equity", "combined"])
async def test_a_one_area_plan_reads_as_the_page_gives_it(plan, monkeypatch):
    doc = await asked(ASKED["valuation"], plan, monkeypatch)
    assert len(plan_lines(doc)) == 1 and "61.4 times" not in D.to_text(doc)


async def test_a_part_paid_out_that_the_plan_closes_is_never_called_not_held(monkeypatch):
    doc = await asked(ASKED["dividends"], "free", monkeypatch)
    assert "not held" not in D.to_text(doc) and "the part of" in plan_lines(doc)[0].lower()


def test_the_line_names_its_plan_and_holds_no_figure():
    assert G.PLANS == part_of("gold") and G.line([]) is None
    doc = {"v": 1, "type": "valuation", "subject": {"kind": "company", "id": "ITC", "name": "ITC"}, "private": False, "cells": {}, "blocks": [
        {"kind": "verdict", "text": "ITC has a P/E."}, {"kind": "sources", "items": [{"id": "s1", "name": "FinLit"}]}]}
    out = G.closed(doc, ["ITC's P/E at its past year ends"])
    assert [b["kind"] for b in out["blocks"]] == ["verdict", "plan", "sources"] and [f for f in D.validate(out) if f.startswith("plan")] == []
    assert G.closed(out, ["more"]) == out and G.closed(doc, []) is doc
    silver = {**out, "blocks": [out["blocks"][0], {"kind": "plan", "plan": "silver", "text": f"The price statistics are part of {part_of('silver')}."}, out["blocks"][2]]}
    assert [f for f in D.validate(silver) if f.startswith("plan")] == []          # what every paid plan opens, in the page's own words for it
    for bad in ("It is closed.", "FinLit doesn't hold it on the Gold plan.", "It was 14 times on the Gold plan."):
        broken = copy.deepcopy(out)
        broken["blocks"][1]["text"] = bad
        assert [f for f in D.validate(broken) if f.startswith("plan")], bad


async def test_the_api_passes_the_member_s_own_tier(monkeypatch):
    src = (Path(S.__file__).parent / "api.py").read_text()
    call = src[src.index("await answersend.build("):][:400]
    assert 'tier="all" if sees_all(ctx) else ctx.plan' in call and "showcase=" in call and "access_levels(doc_plan(ctx))" in call
    key = src[src.index("def cache_key("):][:1400]
    assert "plan_key(ctx)" in key.split("kind =")[-1]          # the kept answer is one plan's


# ------------------------------------------------------------------------------------------------ the other types, before anything is switched on
OTHERS = {"concept": "What is the difference between ROE and ROCE?", "lately": "What happened with Titan in the last month?",
          "management": "Who runs Titan?", "fund": "How has Parag Parikh Flexi Cap Fund done?"}


@pytest.mark.parametrize("kind", list(OTHERS))
async def test_what_the_other_types_say_to_each_plan(kind, monkeypatch):
    """A Free, a Gold and a Platinum member: Gold and Platinum read alike with no line on a plan; Free is told once when Gold's says more, and is never
    told that FinLit holds nothing where a plan is the reason. A type that has no document yet is None for all three (its plain answer stands)."""
    async def names(gw, syms):
        return {}

    async def one(plan):
        monkeypatch.setattr(S.companies, "_cache", {"at": 0.0, "names": [], "symbols": set(), "codes": {}})
        monkeypatch.setattr(S.companies, "names_of", names)
        return await S.build(Site(plan), OTHERS[kind], levels=access_levels(DOC_PLAN[plan]), tier=tier_of(plan))
    free, gold, plat = [await one(p) for p in ("free", "gold", "platinum")]
    assert gold == plat and (free is None) == (gold is None) and gold is not None, kind
    if kind == "fund":                       # every figure a fund answer shows is open to every plan: one and the same document
        assert free == gold and D.validate(gold) == [] and plan_lines(gold) == []
    assert D.validate(free) == D.validate(gold) == [] and plan_lines(gold) == [] and len(plan_lines(free)) <= 1
    text = D.to_text(free)
    if text != D.to_text(gold):
        assert plan_lines(free), kind
    assert not any(D.show(v, "x") in text for v in SECRET)


async def test_a_ranking_is_one_and_the_same_for_every_plan_that_opens_the_results(monkeypatch):
    from test_answer_rank import FIVE, Page, Pool
    docs = []
    for plan in ("free", "gold", "platinum"):
        monkeypatch.setattr(S.companies, "_cache", {"at": 0.0, "names": [], "symbols": set(), "codes": {}})
        docs.append(await S.build(Page(), FIVE, pool=Pool(), levels=access_levels(DOC_PLAN[plan]), tier=tier_of(plan)))
    assert docs[0] == docs[1] == docs[2] and docs[0]["type"] == "ranking" and plan_lines(docs[0]) == []
    # where the page's own gate closes the list there is no half a ranking and no word that FinLit holds none: the plain answer stands
    assert await S.build(Page(locked=True), FIVE, pool=Pool(), levels=("free",), tier="free") is None
