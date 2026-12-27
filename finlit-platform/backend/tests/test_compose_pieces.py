"""WRITER's GENERAL document (the coordinator, 27 Dec 2026): compose() hands its pick over as data ("pieces"), so the text answer and the designed
document read the same pieces in the same order: role (lead, meaning, context, watch), kind (definition, faq, table, formula, steps, series,
fact, header), the text as shown without its cite, source, link, date and Learn doc. Additive: the text answer is unchanged. Every figure is
invented."""
import re

import pytest

from finlit.ask import explain
from test_ask_explain_composer import CAGR, FLOWS, NEUTRAL, Q_CAGR, Q_FLOW, Q_NEUTRAL


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")


def _shown(lines):
    """The text answer's lines that are pieces: not blank, not a numbered heading, not a table's separator row."""
    return [y for y in lines if y.strip() and not re.match(r"^\d\. ", y) and not re.fullmatch(r"\|?(?:\s*:?-{2,}:?\s*\|)+\s*", y.strip())]


@pytest.mark.parametrize("question, lines", [(Q_FLOW, FLOWS), (Q_CAGR, CAGR), (Q_NEUTRAL, NEUTRAL)])
def test_the_pieces_are_the_text_answers_lines_in_the_same_order(on, question, lines):
    got = explain.compose(question, lines)
    shown = _shown(got["lines"])
    printed = [p for p in got["pieces"] if p["shown"]]
    assert len(printed) == len(shown)
    assert all(p["kind"] == "table" for p in got["pieces"] if not p["shown"])      # only a section's table is not printed
    for p, y in zip(printed, shown):
        assert p["text"] and p["text"] in y                                  # the shown text, its cite left off, never reworded
        assert p["role"] in ("lead", "meaning", "context", "watch")
    assert got["pieces"][0]["role"] == "lead"


def test_a_learn_piece_carries_its_source_link_date_and_doc(on):
    p = explain.compose(Q_NEUTRAL, NEUTRAL)["pieces"][0]
    assert p["kind"] == "faq"
    assert p["source"] == ("FinLit Learn: Central bank meetings and the neutral rate › Questions people ask › What is the neutral interest rate, "
                           "and where do central banks think it is?")
    assert p["link"] == "finlitventures.com/learn/economy/central-bank-meetings-and-neutral-rate#faq"
    assert p["date"] == "24 Dec 2026" and p["doc"] == "central-bank-meetings-and-neutral-rate"
    assert "(FinLit Learn" not in p["text"]


def test_the_roles_follow_the_composers_sections(on):
    got = explain.compose(Q_NEUTRAL, NEUTRAL)
    roles = [p["role"] for p in got["pieces"]]
    assert roles[0] == "lead" and "watch" in roles                         # "What to watch next" is the watch section's
    watch = [p for p in got["pieces"] if p["role"] == "watch"]
    assert watch[0]["text"].startswith("The US Federal Reserve's FOMC meets on 26–27 Jan 2027")


@pytest.mark.parametrize("line, kind", [
    ("- Sahyog ratio: Sahyog Bank's net profit divided by its assets. (FinLit Glossary: Sahyog ratio, finlitventures.com/glossary#sahyog-ratio)",
     "definition"),
    ("- A neutral rate is a policy rate. (FinLit Learn: Rates › What the neutral rate is · 24 Dec 2026, finlitventures.com/learn/economy/rates#what)",
     "definition"),
    ("- **Is it rising?** It rose. (FinLit Learn: Rates › Questions people ask › Is it rising? · 24 Dec 2026, finlitventures.com/learn/economy/rates#faq)",
     "faq"),
    ("- Return on assets is net profit divided by total assets. (FinLit Learn: Banks › How to read it · 24 Dec 2026, finlitventures.com/learn/sectors/banks#read)",
     "formula"),
    ("- First open a demat account, then place the order. (FinLit Learn: Investing › Getting started · 24 Dec 2026, finlitventures.com/learn/economy/investing#start)",
     "steps"),
    ("- Output rose 3.1% in Aug 2026, 2.4% in Sep 2026 and 4.0% in Oct 2026. (FinLit Learn: Output › Month by month · 24 Dec 2026, finlitventures.com/learn/economy/output#m)",
     "series"),
    ("| Revenue | ₹2,400 Cr | ₹2,300 Cr | +4.3% |", "table"),
    ("Where it stands, from FinLit's world market screen:", "header"),
    ("- The Vega index closed at 1,200 on 20 Dec 2026. (FinLit's market screen, finlitventures.com/world/markets)", "fact"),
])
def test_each_kind_is_read_off_the_line_and_its_cite(line, kind):
    p = explain.piece_of(line, "context")
    assert p["kind"] == kind, p
    if kind == "table":
        assert p["rows"] == ["Revenue", "₹2,400 Cr", "₹2,300 Cr", "+4.3%"]
    if kind == "definition" and "Glossary" in line:
        assert p["source"] == "FinLit Glossary: Sahyog ratio" and p["link"] == "finlitventures.com/glossary#sahyog-ratio" and p["doc"] is None


def test_a_tables_separator_row_is_no_piece():
    rows = [("context", "| Measure | Q2 | Q1 |"), ("context", "|---|---|---|"), ("context", "| Revenue | ₹2,400 Cr | ₹2,300 Cr |")]
    assert [p["kind"] for p in explain.pieces_of(rows)] == ["table", "table"]


def test_the_text_answer_is_unchanged_by_the_pieces(on):
    got = explain.compose(Q_NEUTRAL, NEUTRAL)
    assert set(got) == {"lines", "parts", "followups", "pieces"}
    assert explain.compose(Q_NEUTRAL, NEUTRAL)["lines"] == got["lines"]
    assert "\n".join(got["lines"]).count("(FinLit Learn:") >= 1              # the text answer keeps its cites


PAGE = {"path": "/learn/economy/vega-rates", "sections": [
    {"key": "est", "title": "Where each bank puts it", "body_html": '<p>Estimates.</p><table class="kd-t"><thead><tr><th>Bank</th><th>Estimate</th>'
     '</tr></thead><tbody><tr><td>Vega Central Bank</td><td>3.1% <span class="kd-term">real</span><button class="kd-i">i</button></td></tr>'
     '<tr><td>Udaan Reserve</td><td>2.4%</td></tr></tbody></table>'},
    {"key": "what", "title": "What it is", "body_html": "<p>No table here.</p>"},
    {"key": "one", "title": "One row", "body_html": "<table><tr><td>Only</td><td>row</td></tr></table>"},
    {"key": "faq", "title": "Questions people ask", "body_html": '<details class="kd-dd" open><summary>What is the Vega rate?</summary><div><p>The'
     ' rate at which Vega Central Bank lends to banks overnight, 3.1% from 4 Dec 2026. It moved 0.25 points, the first move this year.</p></div>'
     '</details><details class="kd-dd"><summary>When does Vega Central Bank meet next?</summary><div><p>The rate at which Vega Central Bank lends sets'
     ' what banks charge, so loans &amp; deposits follow it within weeks.</p></div></details>'}]}
VEGA = "- The Vega rate is 3.1%. (FinLit Learn: Vega rates › Where each bank puts it · 24 Dec 2026, finlitventures.com/learn/economy/vega-rates#est)"


@pytest.fixture
def pack(monkeypatch):
    from finlit.learn import pack as P
    monkeypatch.setattr(explain, "_learn_paths", lambda: {"/learn/economy/vega-rates": (("VEGA", "quick"),)})
    monkeypatch.setattr(P, "doc", lambda did, view="quick": PAGE if did == "VEGA" else None)


def test_a_sections_own_table_follows_its_piece_with_its_rows(pack):
    t = explain.section_table("finlitventures.com/learn/economy/vega-rates#est")
    assert t == {"title": "Where each bank puts it", "rows": [["Bank", "Estimate"], ["Vega Central Bank", "3.1% real"], ["Udaan Reserve", "2.4%"]]}
    got = explain.pieces_of([("lead", VEGA), ("context", VEGA)])
    assert [(p["kind"], p["shown"]) for p in got] == [("fact", True), ("table", False), ("fact", True)]      # once per section
    assert got[1]["rows"] == t["rows"] and got[1]["source"] == "FinLit Learn: Vega rates › Where each bank puts it"
    assert got[1]["link"] == "finlitventures.com/learn/economy/vega-rates#est" and got[1]["role"] == "lead"


@pytest.mark.parametrize("link", ["finlitventures.com/learn/economy/vega-rates#what", "finlitventures.com/learn/economy/vega-rates#one",
                                  "finlitventures.com/learn/economy/vega-rates#nope", "finlitventures.com/learn/economy/other#est",
                                  "finlitventures.com/stocks/VEGA", ""])
def test_no_table_piece_without_a_table_of_two_rows_and_columns_in_that_very_section(pack, link):
    assert explain.section_table(link) is None


def test_a_cite_holding_its_own_brackets_is_read_whole():
    p = explain.piece_of("- Debt funds are sorted by duration. (FinLit Learn: Fund categories › Debt and hybrid categories (part 1) · 24 Dec 2026, "
                         "finlitventures.com/learn/economy/fund-categories#debt)", "context")
    assert p["text"] == "Debt funds are sorted by duration."
    assert p["source"] == "FinLit Learn: Fund categories › Debt and hybrid categories (part 1)"
    assert p["link"] == "finlitventures.com/learn/economy/fund-categories#debt" and p["date"] == "24 Dec 2026"


def test_a_faq_piece_with_answers_run_together_is_split_into_pairs():
    p = explain.piece_of("- The Vega index expects 3.1% in 2026. How fast is Udaan growing? 4.5% a year in Jul–Sep 2026; 4.6% in the first "
                         "nine months. (FinLit Learn: Vega growth › Questions people ask › How fast is the world growing? · 2026-12-21, "
                         "finlitventures.com/learn/economy/vega-growth#faq)", "lead")
    assert p["kind"] == "faq" and p["date"] == "21 Dec 2026"                       # one date form
    assert p["qa"] == [{"q": "How fast is the world growing?", "a": "The Vega index expects 3.1% in 2026."},
                       {"q": "How fast is Udaan growing?", "a": "4.5% a year in Jul–Sep 2026; 4.6% in the first nine months."}]
    assert p["text"].startswith("The Vega index expects 3.1% in 2026. How fast is Udaan growing?")   # the text as shown, unchanged


def test_a_bold_question_leads_the_first_pair():
    assert explain.faq_pairs("**Is it rising?** It rose 2%. Is it high? Not against 2025.", "Rates › Questions people ask › Other?") == [
        {"q": "Is it rising?", "a": "It rose 2%."}, {"q": "Is it high?", "a": "Not against 2025."}]


FAQ_LINK = "finlitventures.com/learn/economy/vega-rates#faq"
CUT = "**What is the Vega rate?** The rate at which Vega Central Bank lends to banks overnight, 3.1% from 4 Dec 2026. It moved 0.25…"
WHOLE = ("**What is the Vega rate?** The rate at which Vega Central Bank lends to banks overnight, 3.1% from 4 Dec 2026. It moved 0.25 points, the"
         " first move this year.")


def test_a_cut_faq_line_carries_its_whole_answer_from_the_learn_pack(pack):
    assert explain.faq_whole(FAQ_LINK, CUT) == WHOLE
    line = "- " + CUT + " (FinLit Learn: Vega rates › Questions people ask › What is the Vega rate? · 24 Dec 2026, " + FAQ_LINK + ")"
    got = explain.pieces_of([("lead", line)], tables=False)
    assert got[0]["kind"] == "faq" and got[0]["text"] == WHOLE
    assert got[0]["qa"] == [{"q": "What is the Vega rate?", "a": WHOLE.split("** ", 1)[1]}]


@pytest.mark.parametrize("link, text", [
    (FAQ_LINK, WHOLE),                                                                          # not cut: kept as it is
    (FAQ_LINK, "**When does Vega Central Bank meet next?** The rate at which Vega Central Bank lends to banks overnight, 3.1%…"),   # another question
    (FAQ_LINK, "**What is the Vega rate?** The rate at which Udaan Reserve lends to banks…"),                               # not its start
    (FAQ_LINK, "**What is the Vega rate?** The rate at…"),                                                                  # too little to tell
    ("finlitventures.com/learn/economy/vega-rates#est", CUT),                                   # another section
    ("finlitventures.com/learn/economy/other#faq", CUT), ("", CUT)])
def test_no_whole_answer_unless_the_cut_text_is_its_start_under_the_same_question(pack, link, text):
    assert explain.faq_whole(link, text) is None


def test_the_entities_of_the_pack_are_read_as_text_and_an_unbold_cut_line_is_matched_on_its_answer(pack):
    got = explain.faq_whole(FAQ_LINK, "The rate at which Vega Central Bank lends sets what banks charge, so loans & deposits…")
    assert got == "The rate at which Vega Central Bank lends sets what banks charge, so loans & deposits follow it within weeks."


def test_a_learn_page_s_faq_questions_are_read_in_the_page_s_order(pack):
    assert explain.faq_questions(FAQ_LINK) == ["What is the Vega rate?", "When does Vega Central Bank meet next?"]
    assert explain.faq_questions("finlitventures.com/learn/economy/vega-rates#est") == []
    assert explain.faq_questions("finlitventures.com/learn/economy/other#faq") == [] and explain.faq_questions("") == []


def test_follow_ups_take_the_page_s_other_faq_questions_never_the_one_asked(pack):
    line = "- " + CUT + " (FinLit Learn: Vega rates › Questions people ask › What is the Vega rate? · 24 Dec 2026, " + FAQ_LINK + ")"
    got = explain.followups_for("Who sits on the board of Vega Central Bank?", [line])
    assert "What is the Vega rate?" in got and len(got) <= 3                               # the cite's own question, after the pinned ones
    got = explain.followups_for("What is Vega Central Bank's rate?", [line])
    assert "When does Vega Central Bank meet next?" in got and "What is the Vega rate?" not in got   # the page's next one, never the one asked


@pytest.mark.parametrize("q", ["How is it different from the Vega 50?", "Is it cheaper than the Vega 50?", "What does this mean for my holding?"])
def test_a_follow_up_leaning_on_a_pronoun_is_never_offered(q):
    assert explain.followups_for("Where did the Vega 50 close?", [f"- Closed at 100. (FinLit Learn: Vega › Questions people ask › {q} · 24 Dec "
                                                                  "2026, finlitventures.com/learn/x#faq)"]) == []


@pytest.mark.parametrize("asked, question, more", [
    ("Who owns Udaan Glass, and are promoter shares pledged?", "What is the promoter holding, and how much of it is pledged?", True),
    ("How is Vegaland's fiscal policy changing?", "Which major economies are growing fastest this year?", True),
    ("Did foreign investors buy or sell in November 2026?", "How much did foreign investors buy or sell this month?", True),
    ("What is the neutral interest rate?", "When is the next RBI meeting?", False),
    ("Where is the RBI's repo rate now?", "When does the RBI meet next?", False),
])
def test_a_follow_up_never_names_a_company_country_or_dated_event_the_member_did_not(asked, question, more):
    assert explain._names_more(asked, question) is more
