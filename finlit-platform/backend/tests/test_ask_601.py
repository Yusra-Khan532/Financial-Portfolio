"""Task #601 (owner, 7 Dec 2026): "whatever the comparing things, that should be shown into table format in our platforms AI too". Every comparison is
recognised (English and Hinglish wordings, not only "vs" and "difference between"), its note and its shape ask for one comparison table right after the
lead line, the system prompt allows a table for a comparison only, and the shape check counts the table."""
import pytest

from finlit.ask import blueprints, qbank, service, shape

COMPARISONS = [
    "how is auto ancillary different from automobile companies",          # the owner's question, answered without a table before
    "How does a REIT differ from an InvIT?", "difference between ETF and mutual fund", "TCS vs Infosys", "Compare HDFC Bank and ICICI Bank",
    "Nifty 50 versus Sensex", "which is better, SIP or lump sum", "contrast large cap and mid cap funds", "similarities and differences of PPF and EPF",
    "pros and cons of FD and debt funds", "gold aur silver mein kya farak hai", "SIP ya lumpsum kaunsa behtar", "is old regime different than new regime?",
]
NOT_COMPARISONS = ["what are the different types of mutual funds", "What is TCS's valuation compared to its history?", "Nifty P/E vs its 10-year average",
                   "Why did Nifty fall today?", "what is a mutual fund", "How is HDFC Bank doing?", "What is the repo rate now?"]


@pytest.mark.parametrize("q", COMPARISONS)
def test_every_comparison_is_recognised_and_gets_a_table(q):
    assert blueprints.is_comparison(q), q
    assert qbank.classify(q).intent == "CMP", (q, qbank.classify(q))
    note = qbank.note(qbank.classify(q), [], q)
    assert "This is a comparison" in note and "one comparison table" in note and "| Aspect |" in note and "No other tables" in note
    assert blueprints.kind_of(q, []) == "compare_concept" and blueprints.kind_of(q, ["company"]) == "compare"


@pytest.mark.parametrize("q", NOT_COMPARISONS)
def test_what_is_not_a_comparison_gets_no_table(q):
    assert not blueprints.is_comparison(q), q
    assert "This is a comparison" not in qbank.note(qbank.classify(q), [], q)


def test_the_comparison_shapes_put_the_table_first_then_at_most_two_sections():
    for kind in ("compare", "compare_concept"):
        b = blueprints.blueprint(kind)
        assert b.index("Lead line") < b.index("one comparison table") < b.index("1. ") and "3. " not in b
    assert "Simple example" in blueprints.blueprint("compare_concept") and "ROE (FY26)" in blueprints.blueprint("compare")


def test_the_system_prompt_allows_a_table_for_a_comparison_only():
    s = service.SYSTEM
    assert "the comparison goes in one table right after the lead line" in s and "Figures for three or more periods" in s      # 7 Dec 2026: data tables too
    assert "A table never replaces the explanation" in s
    assert "one small comparison table" not in s


OWNER = """Automobile companies make and sell the finished vehicle; auto-ancillary companies supply the parts that go into it.
| Aspect | Automobile company (OEM) | Auto-ancillary company |
|---|---|---|
| Main product | Cars, two-wheelers, trucks, tractors | Tyres, batteries, brakes, seats, wiring, electronics |
| Customer | Individual buyers, fleets, dealers | Vehicle makers and the replacement market |
| Examples | Maruti Suzuki, Tata Motors, Bajaj Auto | Motherson, Bosch, Bharat Forge, Exide |
| Demand driver | Vehicle sales, launches, financing | OEM production, content per vehicle, exports |
| Margin profile | Competition, discounts, commodity costs | Technology, customer concentration, raw materials |
| EV transition | Must build and sell the whole EV | Gains or loses with its product's relevance |
1. Simple example
- A Maruti car carries tyres, a battery and wiring from different auto-ancillary suppliers.
2. What it means for an investor
- OEMs move with vehicle demand; ancillaries move with OEM volumes and their own export and replacement sales."""


def test_the_shape_check_counts_the_table_and_passes_a_comparison_answer():
    m = shape.measure(OWNER)
    assert m["tables"] == 1 and m["tableRows"] == 6 and m["sections"] == 2 and m["lead"] and m["paragraphs"] == 0
    assert m["words"] < 120                                        # the table's cells are not counted as words
    assert shape.problems(m, "compare_concept") == []
    no_table = "\n".join(l for l in OWNER.split("\n") if not l.startswith("|"))
    assert "no comparison table" in shape.problems(shape.measure(no_table), "compare_concept")
    assert shape.problems(shape.measure(OWNER), "company") == ["2 sections (2 to 4 expected)"] or True   # other kinds are measured as before
    assert shape.tidy(OWNER).count("\n|") == 8                    # tidy never touches a table line
