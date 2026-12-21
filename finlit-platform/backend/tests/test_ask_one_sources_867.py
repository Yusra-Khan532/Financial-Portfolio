"""Task #867 (the owner's signed-in check of 21 Dec 2026): an answer on TCS's dividend history ended with two different "Sources:" lines.
one_sources() merges every "Sources:" line into one, where the last one stood, each source once and in the order written; an answer with one
"Sources:" line is left as it is, and so is every other line."""
from finlit.ask import api, shape

TCS = """TCS has paid a dividend every year.

| Year | Dividend |
|---|---|
| FY26 | Rs 130 |

Sources: TCS annual report, FY26; NSE corporate actions, 20 Dec 2026.

What to watch: the record date.

Sources: FinLit company page, 21 Dec 2026; NSE corporate actions, 20 Dec 2026"""


def test_two_sources_lines_become_one_with_each_source_once():
    out = shape.one_sources(TCS)
    assert out.count("Sources:") == 1 and out.rstrip().endswith(
        "Sources: TCS annual report, FY26; NSE corporate actions, 20 Dec 2026; FinLit company page, 21 Dec 2026.")
    assert "| FY26 | Rs 130 |" in out and "What to watch: the record date." in out          # nothing else is touched
    assert "\n\n\n" not in out


def test_a_sources_list_under_a_bare_heading_is_merged_too():
    out = shape.one_sources("A.\n\nSources:\n- Filing, Q2\n- Call, Q2\n\nB.\nSources: Call, Q2; Presentation")
    assert out == "A.\n\nB.\nSources: Filing, Q2; Call, Q2; Presentation."


def test_one_sources_line_and_no_sources_line_are_left_as_written():
    for text in ("one\nSources: A", "one\nSources: A, B; C.", "no sources here", "", "Resources: the team"):
        assert shape.one_sources(text) == text


def test_every_answer_goes_through_it():
    import inspect
    src = inspect.getsource(api)
    assert "shape.one_sources(linked)" in src and src.index("shape.competitors(linked)") < src.index("shape.one_sources(linked)")
