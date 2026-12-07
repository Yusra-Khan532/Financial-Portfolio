"""Task #574 (the founder's signed-in live test, 7 Dec 2026, prompt S4 "Compute ITC's EPS growth from FY24 to FY26 on a like-for-like basis
excluding the hotels business. Show the working."): the Formula and Steps lines came back as raw LaTeX ("\\((\\text{FY26 EPS} ÷ \\text{FY24 EPS}
− 1) × 100\\)"). FinLit AI is told to write a formula in plain text; the panel also turns any LaTeX that still arrives into plain text
(frontend/src/lib/plainMath.ts, tested in plainMath574.test.tsx)."""
from finlit.ask.service import SYSTEM


def test_the_prompt_asks_for_plain_text_formulas_never_latex():
    rule = next(l for l in SYSTEM.splitlines() if l.startswith("- Write a formula"))
    assert "plain text" in rule and "÷ × −" in rule
    assert '"Formula: (FY26 EPS ÷ FY24 EPS − 1) × 100"' in rule          # the example reads as it should on the screen
    assert "Never LaTeX" in rule
    for marker in ("\\(", "\\[", "\\text{}", "\\frac{}", "\\%"):          # each marker the founder saw is named as one not to use
        assert marker in rule, marker
    # it sits with the calculation rule it completes, and the rest of the prompt is unchanged around it
    lines = SYSTEM.splitlines()
    at = lines.index(rule)
    assert lines[at - 1].startswith("- Calculations: the formula, the inputs, each step")
    assert lines[at + 1].startswith("- How-to:")
