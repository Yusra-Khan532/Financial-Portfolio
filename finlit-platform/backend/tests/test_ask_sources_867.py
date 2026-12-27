"""Task #867, points 2 and 4 (the owner's member run of 20 Dec 2026): what an answer names as its source.
2. An answer named its source "portfolio_risk, FinLit, 1 year daily to 17 Dec 2026", the internal name of the tool it called: every answer now shows
   the tool's own title instead (shape.tool_names), whichever engine wrote it; an everyday word is never touched.
4. An answer cited "UltraTech presentation, via Multibagg": FinLit never takes from or cites a competitor. The web search never reads a competitor's
   site (tools.COMPETITOR_DOMAINS, blocked), the rules say so, and shape.competitors takes any competitor credit or link out of every answer."""
from pathlib import Path

from finlit.ask import api, service, shape, tools


def test_the_owners_line_names_the_tool_by_its_title():
    out = shape.tool_names("Source: portfolio_risk, FinLit, 1 year daily to 17 Dec 2026", api.TOOL_TITLES)
    assert out == "Source: Portfolio risk, FinLit, 1 year daily to 17 Dec 2026"


def test_every_tool_the_model_can_call_has_a_title_and_code_marks_go_with_the_name():
    assert set(api.TOOL_TITLES) == {n for n, t in tools.BY_NAME.items() if t.title}
    assert all(t.title for t in tools.BY_NAME.values())                                        # no tool without a title to show
    assert shape.tool_names("read with `get_company_card` and get_finlit_prism.", api.TOOL_TITLES) == "read with Company card and FinLit Prism."


def test_text_without_a_tool_name_is_left_exactly_as_it_was():
    for t in ["- The portfolio's risk: beta 1.03 [Portfolio risk, 17 Dec 2026]", "Sources: FinLit company page, 18 Dec 2026", "a get_ well soon card",
              "portfolio risk_ratio", "| ROE | 18.2% |", ""]:
        assert shape.tool_names(t, api.TOOL_TITLES) == t


def test_every_answer_goes_through_it_whichever_engine_wrote_it():
    src = (Path(__file__).resolve().parents[1] / "finlit" / "ask" / "api.py").read_text()
    at = src.index("shape.tool_names(linked, TOOL_TITLES)")
    assert src.index("shape.clean_links(result[\"text\"])") < at < src.index("if v2 and result[\"text\"]")   # with the other mends, not behind the v2 switch


# ------------------------------------------------------------------------------------------------ point 4: never a competitor as a source
def test_the_owners_line_keeps_the_companys_own_source_without_the_competitor():
    assert shape.competitors("Demand was 463 Mt in FY26 (UltraTech presentation, via Multibagg).") == "Demand was 463 Mt in FY26 (UltraTech presentation)."
    assert shape.competitors("Sources: UltraTech presentation via Multibagg, 6 Nov 2026") == "Sources: UltraTech presentation, 6 Nov 2026"


def test_every_kind_of_competitor_credit_and_link_goes():
    cases = {"Source: [multibagg.ai](https://multibagg.ai/stocks/x) and RBI.": "Source: RBI.",
             "As per Multibagg data, margins rose.": "Margins rose.",
             "Growth held. According to Multibagg, demand rose.": "Growth held. Demand rose.",
             "FY26 demand 463 Mt (Multibagg).": "FY26 demand 463 Mt.",
             "See https://www.multibagg.ai/x for more.": "See for more."}
    for t, want in cases.items():
        assert shape.competitors(t) == want, t
    for t in ["A multibagger is a stock that rises many times; FinLit never calls one that.", "Sources: UltraTech presentation, 6 Nov 2026 p.12", ""]:
        assert shape.competitors(t) == t


def test_the_web_search_never_reads_a_competitor_and_the_tool_list_stays_one_cache_entry(monkeypatch):
    assert not any(d.get("name") == "web_search" for d in tools.definitions(world=False))    # WRITER PR 2: off; when turned back on it still blocks competitors
    monkeypatch.setattr(tools, "WEB_ON", True)
    web = [d for d in tools.definitions(world=False) if d.get("name") == "web_search"][0]
    assert web["blocked_domains"] == tools.COMPETITOR_DOMAINS and "multibagg.ai" in web["blocked_domains"] and "allowed_domains" not in web
    assert tools.definitions(world=False) == tools.definitions(world=False)                   # byte for byte the same for every question
    assert "Never use or cite a competitor" in service.SYSTEM


def test_competitors_runs_on_every_answer_after_the_other_mends():
    src = (Path(__file__).resolve().parents[1] / "finlit" / "ask" / "api.py").read_text()
    assert src.index("shape.tool_names(linked, TOOL_TITLES)") < src.index("shape.competitors(linked)") < src.index("if v2 and result[\"text\"]")
