"""Live check of 29 Dec 2026 (#940, #944): a report built before the rules said "no revenue from operations" and, further down, a net margin of 670.91%.
The build's own rule now runs on every read of the stored ratios and summary. The figures are the live ones of State Trading and Lenskart that day."""
import copy
import json
from pathlib import Path

import pytest

from finlit import seo
from finlit.normalize import sanity
from finlit.screener import compute
from finlit.store import Store
from test_seo import BASE
from test_seo_company import sections

LIVE = json.loads((Path(__file__).parent / "fixtures" / "no_sales_ratios_940.json").read_text())
STC, LENS = LIVE["STCINDIA"], LIVE["LENSKART"]
ON_SALES = {"gross_margin", "ebitda_margin", "ebit_margin", "pretax_margin", "operating_margin", "net_margin", "opm", "npm", "asset_turnover", "ps",
            "cash_conversion_cycle", "sales_growth_latest", "revenue_cagr_3y", "sales_cagr"}


def summary_of(ratios):
    s = copy.deepcopy(sections()["summary"])
    s["keyMetrics"] = [{"key": k, "value": ratios["latest"][k]["value"], "period": ratios["latest"][k]["period"]}
                       for k in ("market_cap", "pe", "roe", "sales_cagr", "operating_margin") if k in ratios["latest"]]
    s["strengths"] = [{"key": "sales_cagr", "title": "Steady sales growth", "text": "x", "value": 1}, {"key": "roe", "title": "r", "text": "x", "value": 1}]
    s["watchouts"] = [{"key": "npm", "title": "Thin margins", "text": "x", "value": 1}, {"key": "profit_cagr", "title": "p", "text": "x", "value": 1}, {"key": "current_ratio", "title": "c", "text": "x", "value": 1}]
    return s


def test_state_trading_has_no_ratio_on_sales():
    old = copy.deepcopy(STC["ratios"])
    assert old["latest"]["npm"]["value"] == 670.9 and old["history"]["rows"]["net_margin"][-1] == 670.91, "as members saw it"
    new = sanity.on_ratios(old, STC["financials"])
    assert old == STC["ratios"], "the stored section is not touched"
    assert not ON_SALES & set(new["latest"]) and set(old["latest"]) - set(new["latest"]) <= ON_SALES, "and nothing else goes"
    assert all(v is None for k in ("gross_margin", "net_margin", "operating_margin") for v in new["history"]["rows"][k])
    assert new["history"]["rows"]["roce"] == old["history"]["rows"]["roce"] and new["latest"]["pe"] == old["latest"]["pe"]
    assert new["blanks"]["npm"] == new["blanks"]["operating_margin"] == sanity.NO_SALES_RATIOS and new["blanks"]["ps"].startswith("P/S is not meaningful")
    assert all(k in new["latest"] for g in new["groups"] for k in g["keys"]), "no group lists a ratio without a figure"
    assert sanity.on_ratios(new, STC["financials"]) is new, "a report that follows the rule already is served as it is"


def test_lenskart_keeps_its_known_year_and_loses_only_what_rests_on_the_unknown_ones():
    new = sanity.on_ratios(LENS["ratios"], LENS["financials"])
    for k in ("opm", "npm", "operating_margin", "net_margin", "gross_margin"):
        assert new["latest"].get(k) == LENS["ratios"]["latest"].get(k), k           # FY26 has its revenue
    gone = set(LENS["ratios"]["latest"]) - set(new["latest"])
    assert gone <= {"sales_growth_latest", "revenue_cagr_3y", "revenue_cagr_5y", "sales_cagr"}, gone
    assert new["history"] == LENS["ratios"]["history"]


def test_a_yearly_growth_under_the_quarters_label_goes_and_a_quarters_own_stays():
    """IBULLSLTD: only FY25 has no sales. 163,307.84% is FY26 on FY25's other income, though labelled "Latest quarter vs year ago"."""
    fin, old = LIVE["IBULLSLTD"]["financials"], LIVE["IBULLSLTD"]["ratios"]
    assert old["latest"]["sales_growth_latest"]["value"] == 163307.84 and old["latest"]["sales_growth_latest"]["period"].startswith("Latest quarter")
    new = sanity.on_ratios(old, fin)
    assert set(old["latest"]) - set(new["latest"]) == {"sales_growth_latest"} and new["blanks"]["sales_growth_latest"] == sanity.NO_SALES_RATIOS
    margins = dict(zip(new["history"]["periods"], new["history"]["rows"]["net_margin"]))
    assert margins["FY25"] is None and margins["FY24"] == -686.03 and margins["FY26"] == 31.09, "FY24 had a revenue, if a tiny one"
    q = fin["quarterly"]["pl"]["rows"]["revenue"]
    own = copy.deepcopy(old)
    own["latest"]["sales_growth_latest"]["value"] = round((q[-1] / q[-5] - 1) * 100, 2)
    assert "sales_growth_latest" in sanity.on_ratios(own, fin)["latest"]


def test_every_other_company_keeps_the_very_same_object():
    s = sections()
    s["ratios"] = {"latest": {"npm": {"value": 9.0, "period": "FY26"}}, "history": {"periods": [], "rows": {}}}
    assert not sanity.has_unsold(s["financials"]) and sanity.on_ratios(s["ratios"], s["financials"]) is s["ratios"] and sanity.on_summary(s["summary"], s["financials"]) is s["summary"]
    assert sanity.on_ratios(None, STC["financials"]) is None and sanity.on_ratios({}, None) == {} and sanity.on_summary(None, None) is None
    negative = {"yearly": {"pl": {"periods": ["FY26"], "rows": {"revenue": [-1.0]}}}}
    v = {"latest": {"npm": {"value": 9.0, "period": "FY26"}}}
    assert sanity.on_ratios(v, negative) is v, "rule 2 (a negative revenue) stays the build's"


def test_four_quarters_without_sales_take_the_ttm_margin_though_the_last_year_had_some():
    fin = {"yearly": {"pl": {"periods": ["FY25", "FY26"], "periodEnds": ["2025-03-31", "2026-03-31"], "rows": {"revenue": [90.0, 100.0]}}},
           "quarterly": {"pl": {**STC["financials"]["quarterly"]["pl"]}}}
    v = {"latest": {k: {"value": 9.0, "period": p} for k, p in (("net_margin", "TTM"), ("npm", "FY26"), ("cash_conversion_cycle", "TTM"), ("roe", "TTM"))}}
    assert set(sanity.on_ratios(v, fin)["latest"]) == {"npm", "roe"}


def test_the_summary_and_the_page_text_say_no_margin():
    s = summary_of(STC["ratios"])
    new = sanity.on_summary(s, STC["financials"])
    assert [m["key"] for m in new["keyMetrics"]] == ["market_cap", "pe", "roe"]
    assert [n["key"] for n in new["strengths"]] == ["roe"] and [n["key"] for n in new["watchouts"]] == ["current_ratio"]
    assert len(s["keyMetrics"]) == 5 and sanity.on_summary(new, STC["financials"]) is new
    f = seo.company_facts({"summary": s, "financials": STC["financials"]})
    assert "operating_margin" not in f["metrics"] and "sales_cagr" not in f["metrics"] and f["metrics"]["roe"]["v"] == 7.47
    page = seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", f, None).body
    assert "no revenue from operations" in page and "operating margin of" not in page and "48.6" not in page


@pytest.mark.parametrize("only", [False, True])
def test_a_kept_record_from_before_loses_them_too(only):
    f = seo.company_facts(sections())
    f["metrics"].update(operating_margin={"v": 48.6, "p": "TTM"}, sales_cagr={"v": 5.6, "p": "4Y"})
    said = lambda f: json.dumps(seo.company_answers("Example Industries Ltd", f)) + seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", f, None).body  # noqa: E731
    assert "48.6%" in said(f)
    f["years"]["noSales"] = {f["years"]["to"]: {"income": 9.0, **({"only": True} if only else {})}}
    assert "48.6%" not in said(f) and f["metrics"]["operating_margin"]["v"] == 48.6


def test_the_screener_row_has_none_of_them():
    row = compute.compute({"summary": summary_of(STC["ratios"]), "financials": copy.deepcopy(STC["financials"]), "ratios": copy.deepcopy(STC["ratios"])})
    for k in ("gross_margin", "ebitda_margin", "ebit_margin", "pretax_margin", "operating_margin", "net_margin", "asset_turnover", "cash_cycle", "debtor_days",
              "ps", "sales_growth", "sales_cagr_3y", "sales_cagr_5y", "ev_sales", "capex_to_sales"):
        assert row.get(k) is None, k
    assert row["pe"] is not None and row["roe"] == 7.47


class Redis:
    def __init__(self, etag):
        self.etag = etag

    async def hget(self, _k, field):
        assert field == "financials:etag"
        return self.etag


class Reports:
    """A store double: the stored sections, and how often the financials were read."""
    def __init__(self, sections, name, cached=True):
        self.sections, self.reads = {k: json.dumps(v).encode() for k, v in sections.items()}, 0
        self.fin_tag = f'"no-sales-940-{name}"'          # its own: what a version holds is remembered by its etag across the whole test run
        self.redis = Redis(self.fin_tag.encode() if cached else None)

    async def _section_stored(self, _symbol, _statement, section):
        self.reads += section == "financials"
        return (self.sections[section], self.fin_tag if section == "financials" else '"r1"') if section in self.sections else None


async def test_the_store_serves_it_with_its_own_etag_and_reads_another_company_s_financials_once():
    Store._UNSOLD_SEEN.clear()
    s = Reports(STC, "stc")
    raw = await s._section_stored("X", "standalone", "ratios")
    body, etag = await Store._unsold_restated(s, "STC", "standalone", "ratios", raw)
    assert "npm" not in json.loads(body)["latest"] and etag.startswith('"r1-u') and etag.endswith('"')
    assert (await Store._unsold_restated(s, "STC", "standalone", "ratios", raw)) == (body, etag)
    plain = Reports({"financials": sections()["financials"], "ratios": STC["ratios"]}, "plain")
    raw = await plain._section_stored("X", "consolidated", "ratios")
    for _ in range(3):
        assert (await Store._unsold_restated(plain, "OTHER", "consolidated", "ratios", raw)) is raw, "the very same bytes and etag"
    assert plain.reads == 1
    none = Reports({"ratios": STC["ratios"]}, "none", cached=False)
    assert (await Store._unsold_restated(none, "NOFIN", "standalone", "ratios", raw)) is raw
    broken = Reports({"ratios": 1, "financials": 1}, "broken", cached=False)
    assert (await Store._unsold_restated(broken, "BAD", "standalone", "ratios", raw)) is raw, "a read never fails over this"
