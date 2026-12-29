"""Task #867 (the owner's signed-in check of 22 Dec 2026), the answer mends that need no model (ask/shape.py, run in ask/api.py with the others):
(f) a watchlist answer wrote "date not given" on every name; (g) the portfolio-risk answer said its risk "cannot be measured yet" and still gave
"Stance: Mixed", and named no source."""
import inspect

from finlit.ask import api, shape

WATCH = ("Your watchlist 'Core' holds 3 companies.\n"
         "- Reliable Ventures India Ltd [FinLit watchlists, date not given]\n"
         "- Tata Steel [FinLit watchlists, date not given]\n"
         "- Infosys (date not given)")
RISK = ("Your portfolio's risk cannot be measured yet, because FinLit holds no quantities or weights for your shares.\n\n"
        "- Your portfolio lists HDFCBANK, TCS, INFY, RELIANCE and ITC\n\n"
        "**Stance: Mixed (no measure of risk yet).**\n"
        "Save the quantities in your Equity portfolio and FinLit can work out its beta and volatility.")


def test_a_repeated_date_not_given_is_said_on_no_name():
    out = shape.one_date_note(WATCH)
    assert "date not given" not in out
    assert "- Reliable Ventures India Ltd [FinLit watchlists]" in out and "- Tata Steel [FinLit watchlists]" in out and out.endswith("- Infosys")
    one = "TCS closed at ₹3,410 (date not given)."
    assert shape.one_date_note(one) == one                                                    # said once: kept
    assert shape.one_date_note("Dated 4 Dec 2026.\n- TCS\n- Infosys") == "Dated 4 Dec 2026.\n- TCS\n- Infosys"


def test_no_stance_when_the_answer_says_its_measure_could_not_be_made():
    out = shape.no_stance_unmeasured(RISK)
    assert "Stance" not in out and "cannot be measured yet" in out and out.endswith("work out its beta and volatility.")
    measured = "Your portfolio's beta is 0.92 and its volatility 14.1% a year.\n\n**Stance: Mixed (moderate risk).**\nIt moves a little less than the market."
    assert shape.no_stance_unmeasured(measured) == measured


def test_an_answer_that_read_finlit_and_names_no_source_ends_with_one():
    titles = api.TOOL_TITLES
    out = shape.sources_line(RISK, ["get_my_portfolio", "portfolio_risk", "web_search"], titles)
    assert out.endswith("\n\nSources: FinLit: " + titles["get_my_portfolio"] + ", " + titles["portfolio_risk"])
    assert "web" not in out.split("Sources:")[1].lower()
    named = "Your portfolio holds TCS.\n\nSources: your Equity portfolio"
    assert shape.sources_line(named, ["get_my_portfolio"], titles) == named                    # a source already named
    card = "TCS's ROE is 41.2%."
    assert shape.sources_line(card, ["get_company_card"], titles) == card                      # not the member's own data: page links as before
    assert shape.sources_line("P/E is price over earnings.", [], titles) == "P/E is price over earnings."   # nothing read
    assert shape.sources_line("", ["get_company_card"], titles) == ""


def test_the_mends_run_on_every_answer():
    src = inspect.getsource(api)
    for call in ("shape.one_date_note(linked)", "shape.no_stance_unmeasured(linked)", "shape.sources_line(linked, result[\"tools\"], TOOL_TITLES)"):
        assert call in src, call
