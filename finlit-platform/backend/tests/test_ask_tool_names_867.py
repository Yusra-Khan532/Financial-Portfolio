"""Task #867, point 2 (the owner's member run of 20 Dec 2026): an answer named its source "portfolio_risk, FinLit, 1 year daily to 17 Dec 2026", the
internal name of the tool it called. Every answer now shows the tool's own title instead (shape.tool_names, ask/api.py), whichever engine wrote it;
an everyday word is never touched."""
from pathlib import Path

from finlit.ask import api, shape, tools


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
